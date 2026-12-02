import os

import pytest

from discosapp import nucleo

DATOS = {"blockdevices": [
    {"name": "loop0", "type": "loop", "mountpoint": "/snap/x", "fssize": 10, "fsavail": 0},
    {"name": "zram0", "type": "disk", "mountpoint": "[SWAP]"},
    {"name": "nvme0n1", "type": "disk", "size": 512, "tran": "nvme", "model": "SK hynix ", "children": [
        {"name": "p1", "type": "part", "size": 5, "parttypename": "EFI System", "mountpoint": "/boot/efi",
         "fssize": 5, "fsavail": 4},
        {"name": "p2", "type": "part", "size": 100, "parttypename": "Microsoft basic data", "fstype": "ntfs",
         "mountpoint": None},
        {"name": "p5", "type": "part", "size": 200, "parttypename": "Linux filesystem", "mountpoint": "/", "fstype": "ext4", "fssize": 200, "fsavail": 90},
    ]},
    {"name": "sdb", "type": "disk", "tran": "usb", "rm": True, "children": [
        {"name": "sdb1", "type": "part", "mountpoint": "/media/usuario/PENDRIVE", "fssize": 64, "fsavail": 60},
    ]},
    {"name": "sdc", "type": "disk", "tran": "usb", "children": [{"name": "sdc1", "type": "part", "mountpoint": None}]},
]}


def test_unidades():
    u = nucleo.unidades(DATOS)
    assert [d["dev"] for d in u] == ["nvme0n1", "sdb", "sdc"]  # sin loop ni zram; sdc sin montar igual se ve
    assert u[2]["particiones"] == [] and u[2]["mapa"][0]["nombre"] == "Partición"
    nvme, usb, _ = u
    assert [(m["nombre"], m["tamano"]) for m in nvme["mapa"]] == [
        ("Arranque (EFI)", 5), ("Datos", 100), ("Sistema", 200), ("Sin asignar", 207)]
    assert nvme["tipo"] == "SSD NVMe" and nvme["modelo"] == "SK hynix"
    assert nvme["particiones"] == [{"dev": "p5", "nombre": "Sistema", "punto": "/", "fs": "ext4",
                                    "total": 200, "libre": 90, "usado": 110}]
    assert usb["tipo"] == "USB" and usb["particiones"][0]["nombre"] == "PENDRIVE"


def test_legible():
    assert nucleo.legible(512) == "512 B"
    assert nucleo.legible(93_920_800_768) == "93,9 GB"
    assert nucleo.legible(2_000_000_000_000) == "2,00 TB"


def test_lsblk_real():
    assert any(p["punto"] == "/" for d in nucleo.unidades() for p in d["particiones"])


def _nvme(usado=1, errores=0, spare=100):
    return {k: {"data": v} for k, v in (("percent_used", usado), ("media_errors", errores),
                                        ("avail_spare", spare), ("spare_thresh", 50))}


def test_salud_nvme():
    assert nucleo.salud_nvme(_nvme(1), []) == (99, "Buena")
    assert nucleo.salud_nvme(_nvme(45), []) == (55, "Desgastado")
    assert nucleo.salud_nvme(_nvme(120), []) == (0, "Desgastado")
    assert nucleo.salud_nvme(_nvme(1, errores=3), []) == (99, "Revisar")
    assert nucleo.salud_nvme(_nvme(1), ["spare"]) == (99, "Revisar")
    assert nucleo.salud_nvme(_nvme(1, spare=40), []) == (99, "Revisar")


def test_salud_ata():
    attrs = [[9, "power-on-hours", 0, 98, 98, 0, 0, 0, {}], [231, "ssd-life-left", 0, 87, 87, 10, 0, 0, {}]]
    assert nucleo.salud_ata(attrs, False, 0) == (87, "Buena")
    assert nucleo.salud_ata(attrs, False, 5) == (87, "Revisar")
    assert nucleo.salud_ata([], False, 0) == (None, "Buena")  # disco duro: sin % de vida


@pytest.mark.skipif("CI" in os.environ or not os.path.exists("/dev/nvme0n1"), reason="sin NVMe real con udisks")
def test_salud_real():
    pct, estado, horas = nucleo.salud("nvme0n1")
    assert estado and 0 <= pct <= 100 and horas > 0


def test_iconos_cargan():
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication(["x", "-platform", "offscreen"])
    from discosapp import iconos
    for estilo in iconos.ESTILOS:
        for tipo in iconos.FORMAS:
            assert not iconos.icono(tipo, estilo, "#38bdf8").pixmap(48).isNull(), (estilo, tipo)


def test_orden_sistema_primero():
    invertido = {"blockdevices": DATOS["blockdevices"][::-1]}  # USB antes que el NVMe
    assert [d["dev"] for d in nucleo.unidades(invertido)] == ["nvme0n1", "sdc", "sdb"]


def test_cifrado_y_serie():
    luks = {"name": "sda", "type": "disk", "serial": " ABC ", "children": [
        {"name": "sda1", "type": "part", "fstype": "crypto_LUKS", "children": [{"name": "root", "type": "crypt"}]}]}
    d = nucleo.unidades({"blockdevices": [luks]})[0]
    assert d["cifrado"] and d["serie"] == "ABC"
    assert not nucleo.unidades(DATOS)[0]["cifrado"]


def test_normalizar_lsblk_viejo():
    d = {"size": "100", "fsavail": "", "rm": "1", "rota": "0", "children": [{"size": "40", "hotplug": "0"}]}
    nucleo.normalizar(d)
    assert d == {"size": 100, "fsavail": None, "rm": True, "rota": False, "children": [{"size": 40, "hotplug": False}]}


@pytest.mark.skipif("CI" in os.environ or not os.path.exists("/dev/nvme0n1"), reason="sin NVMe real con udisks")
def test_detalle():
    assert nucleo.bruto_ata(46_000_000_000, 2) == "12 777 h" and nucleo.bruto_ata(310150, 4) == "37 °C"
    assert nucleo.detalle("no-existe") == ([], [], [])
    datos, cab, filas = nucleo.detalle("nvme0n1")
    assert dict(datos)["Firmware"] and cab == ["Atributo", "Valor"] and dict(filas)["Errores de medio"] == "0"
