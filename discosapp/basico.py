#!/usr/bin/env python3
"""Versión básica de Discos (espacio, particiones y salud) con tkinter: gasta unas 3 veces menos RAM que la de Qt."""
import subprocess
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from discosapp import nucleo
from discosapp.inicio import al_iniciar, cambiar_modo, poner_al_iniciar

CADA = 3000  # ms entre lecturas: así aparece un USB recién conectado
FONDO, TARJETA, TEXTO, SUAVE, PISTA = "#f4f6f8", "#ffffff", "#1f2933", "#66737f", "#e1e6eb"
OK, AVISO, PELIGRO = "#2b91b3", "#d97706", "#dc2626"
SERIE = ["#63b4bf", "#eb9fc2", "#2b91b3", "#a3d9bf", "#b45167", "#e86da5"]
LETRA = ("Sans", 10)


def color_uso(frac):
    return OK if frac < 0.75 else AVISO if frac < 0.9 else PELIGRO


def barra(padre, frac, color, ancho=360, alto=14):
    c = tk.Canvas(padre, width=ancho, height=alto, bg=TARJETA, highlightthickness=0)
    c.create_rectangle(0, 0, ancho, alto, fill=PISTA, outline="")
    c.create_rectangle(0, 0, max(ancho * frac, 3), alto, fill=color, outline="", tags="lleno")
    return c


class App:
    def __init__(self, raiz):
        self.raiz, self.firma, self.elegido, self.salud = raiz, None, None, {}
        raiz.title("Discos")
        raiz.geometry("900x640")
        raiz.configure(bg=FONDO)
        try:
            raiz.iconphoto(True, tk.PhotoImage(file=str(Path(__file__).with_name("icono.png"))))
        except tk.TclError:
            pass  # sin icono png: tk no lee svg
        arriba = tk.Frame(raiz, bg=FONDO)
        arriba.pack(fill="x", padx=16, pady=(14, 6))
        tk.Label(arriba, text="Discos", font=("Sans", 18, "bold"), bg=FONDO, fg=TEXTO).pack(side="left")
        self.resumen = tk.Label(arriba, bg=FONDO, fg=SUAVE, font=LETRA)
        self.resumen.pack(side="left", padx=14)
        tk.Button(arriba, text="▣ Modo completo", command=lambda: cambiar_modo("completo"), relief="flat",
                  bg=TARJETA).pack(side="right")
        tk.Button(arriba, text="⟳ Actualizar", command=self.recargar, relief="flat", bg=TARJETA).pack(side="right", padx=8)
        self.selector = tk.Frame(raiz, bg=FONDO)
        self.selector.pack(fill="x", padx=16)
        self.cuerpo = tk.Frame(raiz, bg=FONDO)
        self.cuerpo.pack(fill="both", expand=True, padx=16, pady=10)
        pie = tk.Frame(raiz, bg=FONDO)
        pie.pack(fill="x", padx=16, pady=(0, 10))
        tk.Label(pie, text="Clic en una partición para abrirla. Se actualiza solo al conectar o quitar un USB.",
                 bg=FONDO, fg=SUAVE, font=LETRA).pack(side="left")
        tk.Label(pie, text="Abrir al iniciar Zorin", bg=FONDO, fg=TEXTO, font=LETRA).pack(side="right")
        self.interruptor = tk.Canvas(pie, width=38, height=20, bg=FONDO, highlightthickness=0, cursor="hand2")
        self.interruptor.pack(side="right", padx=6)
        self.interruptor.bind("<Button-1>", lambda _e: self.pintar_interruptor(not self.inicio))
        self.inicio = al_iniciar()
        self.pintar_interruptor(self.inicio, guardar=False)
        self.refrescar()

    def pintar_interruptor(self, si, guardar=True):
        """Interruptor tipo píldora: gris apagado, color del tema encendido."""
        if guardar:
            poner_al_iniciar(si)
        self.inicio, c = si, self.interruptor
        c.delete("all")
        color = OK if si else "#b8c2cc"
        c.create_oval(0, 0, 20, 20, fill=color, outline="")
        c.create_oval(18, 0, 38, 20, fill=color, outline="")
        c.create_rectangle(10, 0, 28, 20, fill=color, outline="")
        x = 20 if si else 2
        c.create_oval(x, 2, x + 16, 18, fill="#ffffff", outline="")

    def recargar(self):
        self.firma, self.salud = None, {}
        self.refrescar(repetir=False)

    def refrescar(self, repetir=True):
        try:
            discos = nucleo.unidades()
        except (OSError, ValueError, subprocess.SubprocessError):
            discos = None  # lsblk falló esta vez: se queda lo último mostrado
        if discos is not None:
            libre = sum(p["libre"] for d in discos for p in d["particiones"])
            total = sum(p["total"] for d in discos for p in d["particiones"])
            self.resumen.config(text=f"{nucleo.legible(libre)} libres de {nucleo.legible(total)} en {len(discos)} "
                                     f"{'unidad' if len(discos) == 1 else 'unidades'}")
            firma = [(d["dev"], [(p["punto"], p["libre"]) for p in d["particiones"]], len(d["mapa"])) for d in discos]
            if firma != self.firma:  # solo se redibuja si cambió algo
                self.firma, self.discos = firma, discos
                self.construir()
        if repetir:
            self.raiz.after(CADA, self.refrescar)

    def construir(self):
        for w in self.selector.winfo_children():
            w.destroy()
        if self.elegido not in [d["dev"] for d in self.discos]:
            self.elegido = self.discos[0]["dev"] if self.discos else None
        for d in self.discos:
            activo = d["dev"] == self.elegido
            tk.Button(self.selector, text=f"{d['modelo']}\n{d['tipo']} · {nucleo.legible(d['tamano'])}",
                      relief="flat", padx=12, pady=6, bg=OK if activo else TARJETA, fg="#fff" if activo else TEXTO,
                      command=lambda dev=d["dev"]: self.elegir(dev)).pack(side="left", padx=(0, 8))
        for w in self.cuerpo.winfo_children():
            w.destroy()
        d = next((d for d in self.discos if d["dev"] == self.elegido), None)
        if d is None:
            tk.Label(self.cuerpo, text="No hay unidades montadas.", bg=FONDO, fg=SUAVE).pack(anchor="w")
            return
        t = tk.Frame(self.cuerpo, bg=TARJETA, padx=16, pady=12)
        t.pack(fill="both", expand=True)
        tk.Label(t, text=f"{d['modelo']}   ·   {d['tipo']}   ·   {nucleo.legible(d['tamano'])}",
                 font=("Sans", 12, "bold"), bg=TARJETA, fg=TEXTO).pack(anchor="w")
        if d["dev"] not in self.salud:
            self.salud[d["dev"]] = nucleo.salud(d["dev"])  # busctl es lento: una vez por disco
        pct, estado, horas = self.salud[d["dev"]]
        if estado is None:
            texto, color = "Salud: sin datos (este tipo de unidad no la informa)", SUAVE
        else:
            color = {"Buena": OK, "Desgastado": AVISO}.get(estado, PELIGRO)
            texto = "  ·  ".join(x for x in (f"Salud {pct}%" if pct is not None else "Salud", estado,
                                             f"{horas:,} h de uso".replace(",", " ") if horas else "") if x)
        fila = tk.Frame(t, bg=TARJETA)
        fila.pack(anchor="w", pady=(6, 10))
        tk.Button(fila, text=texto + "  ›", fg=color, bg=TARJETA, relief="flat", cursor="hand2",
                  command=lambda: self.detalle(d["dev"], texto, color)).pack(side="left")
        tk.Label(fila, text=f"Serie: {d['serie'] or 'no informa'}  ·  {'🔒 Cifrado' if d['cifrado'] else 'Sin cifrar'}",
                 bg=TARJETA, fg=SUAVE, font=LETRA).pack(side="left", padx=12)
        # Mapa: un trozo por partición, proporcional a su tamaño
        tk.Label(t, text=f"Particiones ({len(d['mapa'])})", bg=TARJETA, fg=SUAVE, font=LETRA).pack(anchor="w")
        mapa = tk.Canvas(t, height=26, bg=TARJETA, highlightthickness=0)
        mapa.pack(fill="x", pady=(2, 4))
        colores = {m["dev"]: PISTA if m["nombre"] == "Sin asignar" else SERIE[i % len(SERIE)]
                   for i, m in enumerate(d["mapa"])}
        mapa.bind("<Configure>", lambda e: self.pintar_mapa(mapa, d["mapa"], colores, e.width))
        leyenda = tk.Frame(t, bg=TARJETA)
        leyenda.pack(anchor="w", pady=(0, 10))
        for i, m in enumerate(d["mapa"]):
            tk.Label(leyenda, text="■", fg=colores[m["dev"]], bg=TARJETA).grid(row=i // 3, column=(i % 3) * 2)
            tk.Label(leyenda, text=f"{m['nombre']}  {nucleo.legible(m['tamano'])} {m['fs']}", bg=TARJETA, fg=TEXTO,
                     font=LETRA).grid(row=i // 3, column=(i % 3) * 2 + 1, sticky="w", padx=(0, 14))
        for p in d["particiones"]:
            frac = p["usado"] / p["total"]
            f = tk.Frame(t, bg=TARJETA, cursor="hand2")
            f.pack(fill="x", pady=4)
            tk.Label(f, text=p["nombre"], font=("Sans", 11, "bold"), bg=TARJETA, fg=TEXTO, width=16,
                     anchor="w").grid(row=0, column=0, sticky="w")
            barra(f, frac, colores.get(p["dev"]) or color_uso(frac)).grid(row=0, column=1, padx=8)
            tk.Label(f, text=f"{frac * 100:.0f}%  ·  {nucleo.legible(p['libre'])} libres de {nucleo.legible(p['total'])}"
                             f"  ·  {p['fs']}  ·  {p['punto']}", bg=TARJETA, fg=SUAVE, font=LETRA).grid(row=0, column=2, sticky="w")
            for w in (f, *f.winfo_children()):
                w.bind("<Button-1>", lambda _e, punto=p["punto"]: subprocess.Popen(["xdg-open", punto],
                                                                                   start_new_session=True))

    def pintar_mapa(self, c, partes, colores, ancho):
        c.delete("all")
        total, minimo, hueco = sum(p["tamano"] for p in partes) or 1, 8, 3
        util = max(0, ancho - hueco * (len(partes) - 1) - minimo * len(partes))
        x = 0
        for p in partes:
            w = minimo + util * p["tamano"] / total
            c.create_rectangle(x, 0, x + w, 26, fill=colores[p["dev"]], outline="")
            x += w + hueco

    def elegir(self, dev):
        self.elegido = dev
        self.construir()

    def detalle(self, dev, salud, color):
        """Datos del disco y tabla SMART, como en Discos."""
        datos, cabecera, filas = nucleo.detalle(dev)
        v = tk.Toplevel(self.raiz, bg=FONDO, padx=16, pady=14)
        v.title(f"Detalle de {dev}")
        v.geometry("700x620")
        tk.Label(v, text=salud, font=("Sans", 15, "bold"), fg=color, bg=FONDO).pack(anchor="w")
        rejilla = tk.Frame(v, bg=FONDO)
        rejilla.pack(fill="x", pady=10)
        for i, (nombre, valor) in enumerate(datos):
            tk.Label(rejilla, text=nombre, fg=SUAVE, bg=FONDO, font=LETRA).grid(row=i // 2, column=(i % 2) * 2, sticky="w")
            tk.Label(rejilla, text=str(valor), fg=TEXTO, bg=FONDO, font=LETRA).grid(row=i // 2, column=(i % 2) * 2 + 1,
                                                                                    sticky="w", padx=(8, 24))
        if filas:
            tabla = ttk.Treeview(v, columns=cabecera, show="headings")
            for col in cabecera:
                tabla.heading(col, text=col)
                tabla.column(col, width=90 if len(cabecera) > 2 else 300)
            for fila in filas:
                tabla.insert("", "end", values=fila)
            tabla.pack(fill="both", expand=True)
        else:
            tk.Label(v, text="Esta unidad no informa datos SMART (es normal en memorias USB).", fg=SUAVE,
                     bg=FONDO).pack(anchor="w")
        tk.Button(v, text="Cerrar", command=v.destroy).pack(anchor="e", pady=(10, 0))


def main(yo):
    raiz = tk.Tk()
    App(raiz)

    def atender():
        try:
            yo.accept()[0].close()
            raiz.deiconify()
            raiz.lift()
            raiz.focus_force()
        except BlockingIOError:
            pass
        raiz.after(400, atender)  # otra copia pidió abrirse: se muestra esta

    atender()
    raiz.mainloop()
