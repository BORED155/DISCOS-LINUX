"""Lee las unidades conectadas con lsblk (viene en todo Linux, no necesita permisos)."""
import json
import os
import subprocess

COLUMNAS = "NAME,TYPE,SIZE,PARTTYPENAME,FSTYPE,FSAVAIL,FSSIZE,MOUNTPOINT,LABEL,TRAN,RM,HOTPLUG,ROTA,MODEL,SERIAL"
NOMBRES = {"/": "Sistema", "/home": "Personal", "/mnt/windows": "Windows"}
TIPOS = {"EFI System": "Arranque (EFI)", "EFI (FAT-12/16/32)": "Arranque (EFI)", "Microsoft reserved": "Reservada de Windows",
         "Windows recovery environment": "Recuperación de Windows", "Linux swap": "Intercambio (swap)",
         "BIOS boot": "Arranque (BIOS)"}
# Solo si la partición no está montada (montada se nombra por su carpeta)
GENERICOS = {"Microsoft basic data": "Datos", "HPFS/NTFS/exFAT": "Datos", "W95 FAT32": "Datos",
             "W95 FAT32 (LBA)": "Datos", "Linux filesystem": "Linux", "Linux": "Linux"}


def leer():
    r = subprocess.run(["lsblk", "-J", "-b", "-o", COLUMNAS], capture_output=True, text=True, timeout=10)
    datos = json.loads(r.stdout or "{}")
    for d in datos.get("blockdevices", []):
        normalizar(d)
    return datos


def normalizar(d):
    """lsblk anterior a 2.38 (Ubuntu 22.04, Zorin 17) da números como texto y "0"/"1" en vez de true/false."""
    for k in ("size", "fsavail", "fssize"):
        if isinstance(d.get(k), str):
            d[k] = int(d[k]) if d[k].isdigit() else None
    for k in ("rm", "hotplug", "rota"):
        if isinstance(d.get(k), str):
            d[k] = d[k] == "1"
    for h in d.get("children", []):
        normalizar(h)


def tipo_de(d):
    if d.get("type") == "rom":
        return "CD/DVD"
    if d.get("tran") == "usb":
        return "USB"
    if d.get("rm") or d.get("hotplug"):
        return "Extraíble"
    if d.get("tran") == "nvme":
        return "SSD NVMe"
    return "Disco duro" if d.get("rota") else "SSD"


def nombre_de(p):
    if p.get("label"):
        return p["label"]
    punto = p["mountpoint"]
    return NOMBRES.get(punto) or os.path.basename(punto) or punto


def mapa(d):
    """Todas las particiones del disco en orden, montadas o no, más el espacio sin asignar."""
    partes = [h for h in d.get("children", []) if h.get("type") == "part"] or [d]
    salida = [{"dev": p["name"], "nombre": nombre_mapa(p), "fs": p.get("fstype") or "", "tamano": p.get("size") or 0,
               "punto": p.get("mountpoint")} for p in partes]
    libre = (d.get("size") or 0) - sum(p["tamano"] for p in salida)
    if libre > (d.get("size") or 0) * 0.01:  # menos del 1 % es alineación, no espacio útil
        salida.append({"dev": "", "nombre": "Sin asignar", "fs": "", "tamano": libre, "punto": None})
    return salida


def nombre_mapa(p):
    tipo = p.get("parttypename")
    if p.get("label") or (tipo not in TIPOS and (p.get("mountpoint") or "").startswith("/")):
        return nombre_de(p)
    return TIPOS.get(tipo) or GENERICOS.get(tipo) or tipo or p.get("fstype") or "Partición"


def particiones(nodo, vistos):
    """Particiones montadas del nodo y sus hijos (LVM, cifradas…), sin repetir puntos de montaje."""
    p, punto = nodo, nodo.get("mountpoint")
    # /boot y /boot/efi son del arranque: el usuario no guarda nada ahí
    if punto and punto.startswith("/") and not punto.startswith(("/boot", "/snap")) and p.get("fssize") \
            and punto not in vistos:
        vistos.add(punto)
        total, libre = p["fssize"], p.get("fsavail") or 0
        yield {"dev": p["name"], "nombre": nombre_de(p), "punto": punto, "fs": p.get("fstype") or "",
               "total": total, "libre": libre, "usado": total - libre}
    for hijo in nodo.get("children", []):
        yield from particiones(hijo, vistos)


def unidades(datos=None):
    """Discos físicos con sus particiones montadas y el mapa de todas. Se omiten loop (snaps) y zram (swap en memoria)."""
    datos = leer() if datos is None else datos
    vistos, salida = set(), []
    for d in datos.get("blockdevices", []):
        if d.get("type") not in ("disk", "rom") or d["name"].startswith(("loop", "zram")):
            continue
        if d.get("type") == "rom" and not d.get("fstype"):
            continue  # lector de CD vacío
        salida.append({"dev": d["name"], "modelo": (d.get("model") or d["name"]).strip(), "tipo": tipo_de(d),
                       "serie": (d.get("serial") or "").strip(), "cifrado": cifrado(d),
                       "tamano": d.get("size") or 0, "particiones": list(particiones(d, vistos)), "mapa": mapa(d)})
    # Primero el disco del sistema, luego los internos y al final USB, extraíbles y CD
    return sorted(salida, key=lambda d: (not any(p["punto"] == "/" for p in d["particiones"]),
                                         d["tipo"] in ("USB", "Extraíble", "CD/DVD")))


def cifrado(nodo):
    """True si el disco o algo dentro tiene LUKS/BitLocker (lsblk no lee la clave, solo el tipo)."""
    return nodo.get("fstype") in ("crypto_LUKS", "BitLocker") or nodo.get("type") == "crypt" \
        or any(cifrado(h) for h in nodo.get("children", []))


def legible(n):
    """Como lo muestra Archivos: GB decimales, con coma."""
    for unidad in ("B", "KB", "MB", "GB"):
        if n < 1000:
            return f"{n:.0f} {unidad}" if unidad in ("B", "KB") else f"{n:.1f} {unidad}".replace(".", ",")
        n /= 1000
    return f"{n:.2f} TB".replace(".", ",")


UD = "org.freedesktop.UDisks2"
# Atributos SMART de SSD SATA cuyo valor normalizado es el % de vida que queda (cada marca usa uno)
VIDA_ATA = (231, 233, 177, 202, 169)


def _bus(*args):
    r = subprocess.run(["busctl", "--json=short", *args], capture_output=True, text=True, timeout=10)
    return json.loads(r.stdout)["data"] if r.returncode == 0 and r.stdout else None


def _prop(ruta, interfaz, nombre):
    return _bus("get-property", UD, ruta, f"{UD}.{interfaz}", nombre)


def salud_nvme(attrs, avisos):
    """(porcentaje, estado). La salud es 100 − desgaste que reporta el propio disco."""
    pct = max(0, 100 - attrs["percent_used"]["data"])
    malo = avisos or attrs["media_errors"]["data"] or attrs["avail_spare"]["data"] < attrs["spare_thresh"]["data"]
    return pct, "Revisar" if malo else ("Buena" if pct >= 70 else "Desgastado")


def salud_ata(attrs, fallando, sectores):
    vida = next((a[3] for i in VIDA_ATA for a in attrs if a[0] == i and 0 < a[3] <= 100), None)
    if fallando or sectores:
        return vida, "Revisar"
    return vida, "Buena" if vida is None or vida >= 70 else "Desgastado"


def salud(dev):
    """(porcentaje o None, estado, horas de uso o None); estado None si el disco no da SMART (p. ej. USB)."""
    try:
        drive = _bus("get-property", UD, f"/org/freedesktop/UDisks2/block_devices/{dev}", f"{UD}.Block", "Drive")
        if not drive or drive == "/":
            return None, None, None
        attrs = _bus("call", UD, drive, f"{UD}.NVMe.Controller", "SmartGetAttributes", "a{sv}", "0")
        if attrs:
            return (*salud_nvme(attrs[0], _prop(drive, "NVMe.Controller", "SmartCriticalWarning")),
                    _prop(drive, "NVMe.Controller", "SmartPowerOnHours"))
        if _prop(drive, "Drive.Ata", "SmartEnabled"):
            attrs = _bus("call", UD, drive, f"{UD}.Drive.Ata", "SmartGetAttributes", "a{sv}", "0") or [[]]
            segundos = _prop(drive, "Drive.Ata", "SmartPowerOnSeconds")
            return (*salud_ata(attrs[0], _prop(drive, "Drive.Ata", "SmartFailing"),
                               _prop(drive, "Drive.Ata", "SmartNumBadSectors")), segundos and segundos // 3600)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        pass  # sin udisks o sin datos: se muestra "sin datos", nunca rompe la ventana
    return None, None, None


def _grados(kelvin):
    return f"{kelvin - 273} °C" if kelvin else "—"


def _horas(h):
    return f"{h:,} h".replace(",", " ") if h else "—"


AUTOPRUEBA = {"success": "Correcta", "inprogress": "En curso", "aborted": "Cancelada", "": "Nunca hecha"}


# Unidad del valor "bruto" ATA según udisks: 2 = ms, 3 = sectores, 4 = mili-kelvin
def bruto_ata(valor, unidad):
    if unidad == 2:
        return _horas(valor // 3_600_000) if valor >= 3_600_000 else f"{valor} ms"
    if unidad == 3:
        return f"{valor} sectores"
    if unidad == 4:
        return f"{valor / 1000 - 273.15:.0f} °C"
    return str(valor)


def detalle(dev):
    """Todo lo que el disco informa, como CrystalDiskInfo: (datos [(nombre, valor)], cabecera, filas de la tabla SMART)."""
    try:
        drive = _bus("get-property", UD, f"/org/freedesktop/UDisks2/block_devices/{dev}", f"{UD}.Block", "Drive")
        if not drive or drive == "/":
            return [], [], []
        d = lambda n: _prop(drive, "Drive", n)
        rpm = d("RotationRate")
        datos = [("Modelo", d("Model") or "—"), ("Fabricante", d("Vendor") or "—"), ("Firmware", d("Revision") or "—"),
                 ("Número de serie", d("Serial") or "—"), ("Capacidad", legible(d("Size") or 0)),
                 ("Conexión", d("ConnectionBus") or "interna"),
                 ("Rotación", "SSD (sin partes móviles)" if rpm == 0 else f"{rpm} RPM" if rpm and rpm > 0 else "—"),
                 ("Extraíble", "Sí" if d("Removable") else "No")]
        attrs = _bus("call", UD, drive, f"{UD}.NVMe.Controller", "SmartGetAttributes", "a{sv}", "0")
        if attrs:
            a = {k: v["data"] for k, v in attrs[0].items()}
            n = lambda nombre: _prop(drive, "NVMe.Controller", nombre)
            datos += [("Interfaz", f"NVMe {n('NVMeRevision') or ''}".strip()), ("Temperatura", _grados(n("SmartTemperature"))),
                      ("Horas encendido", _horas(n("SmartPowerOnHours"))), ("Autoprueba", AUTOPRUEBA.get(n("SmartSelftestStatus"), n("SmartSelftestStatus") or "—"))]
            filas = [("Desgaste usado", f"{a['percent_used']} %"),
                     ("Repuesto disponible", f"{a['avail_spare']} % (mínimo {a['spare_thresh']} %)"),
                     ("Total leído", legible(a["total_data_read"])), ("Total escrito", legible(a["total_data_written"])),
                     ("Veces encendido", a["power_cycles"]), ("Apagados inseguros", a["unsafe_shutdowns"]),
                     ("Errores de medio", a["media_errors"]), ("Registros de error", a["num_err_log_entries"]),
                     ("Minutos ocupado", a["ctrl_busy_time"]),
                     ("Temperatura de aviso", _grados(a["wctemp"])), ("Temperatura crítica", _grados(a["cctemp"])),
                     ("Minutos sobre aviso", a["warning_temp_time"]), ("Minutos sobre crítica", a["critical_temp_time"])]
            return datos, ["Atributo", "Valor"], [(k, str(v)) for k, v in filas]
        if _prop(drive, "Drive.Ata", "SmartEnabled"):
            ata = lambda nombre: _prop(drive, "Drive.Ata", nombre)
            segundos = ata("SmartPowerOnSeconds")
            datos += [("Interfaz", "SATA"), ("Temperatura", _grados(round(ata("SmartTemperature") or 0))),
                      ("Horas encendido", _horas(segundos and segundos // 3600)),
                      ("Sectores dañados", ata("SmartNumBadSectors")), ("Autoprueba", AUTOPRUEBA.get(ata("SmartSelftestStatus"), ata("SmartSelftestStatus") or "—"))]
            attrs = _bus("call", UD, drive, f"{UD}.Drive.Ata", "SmartGetAttributes", "a{sv}", "0") or [[]]
            filas = [(f"{a[0]:02X}", a[1], str(a[3]), str(a[4]), str(a[5]), bruto_ata(a[6], a[7])) for a in attrs[0]]
            return datos, ["ID", "Atributo", "Actual", "Peor", "Umbral", "Bruto"], filas
        return datos, [], []
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        return [], [], []
