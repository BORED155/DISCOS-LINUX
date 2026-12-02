"""Arranque: una sola copia y elige la versión. La básica (tkinter) nunca carga Qt, así gasta ~3 veces menos RAM."""
import os
import socket
import sys
from pathlib import Path

MODO = Path.home() / ".config" / "discos" / "modo"
AUTOARRANQUE = Path.home() / ".config" / "autostart" / "discos.desktop"


def al_iniciar():
    return AUTOARRANQUE.exists()


def poner_al_iniciar(si):
    """Abre Discos al entrar en Zorin (estándar XDG: un .desktop en ~/.config/autostart)."""
    if not si:
        AUTOARRANQUE.unlink(missing_ok=True)
        return
    AUTOARRANQUE.parent.mkdir(parents=True, exist_ok=True)
    AUTOARRANQUE.write_text("[Desktop Entry]\nType=Application\nName=Discos\n"
                            f"Exec={Path(sys.executable).with_name('discos')}\n"
                            f"Icon={Path(__file__).with_name('icono.svg')}\nTerminal=false\n")


def cambiar_modo(modo):
    """Guarda la versión elegida y reinicia el programa en ella (el socket se cierra solo al reemplazar el proceso)."""
    MODO.parent.mkdir(parents=True, exist_ok=True)
    MODO.write_text(modo)
    if getattr(sys, "frozen", False):  # versión empaquetada (.deb): el ejecutable ya arranca aquí
        os.execv(sys.executable, [sys.executable])
    os.execv(sys.executable, [sys.executable, "-m", "discosapp.inicio"])


def main():
    if getattr(sys, "frozen", False):
        # PyInstaller apunta LD_LIBRARY_PATH a sus librerías; xdg-open, gsettings y xprop deben usar las del sistema
        os.environ.pop("LD_LIBRARY_PATH", None)
        if "LD_LIBRARY_PATH_ORIG" in os.environ:
            os.environ["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH_ORIG"]
    # Nombre abstracto: Linux lo libera solo al cerrarse. Si ya hay una copia, se le avisa para que se muestre.
    yo = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        yo.bind("\0discos")
    except OSError:
        try:
            socket.socket(socket.AF_UNIX, socket.SOCK_STREAM).connect("\0discos")
        except OSError:
            pass
        return
    yo.listen(1)
    yo.setblocking(False)
    try:
        basica = MODO.read_text().strip() == "basico"
    except OSError:
        basica = False
    if basica:
        from discosapp import basico as version
    else:
        from discosapp import __main__ as version
    version.main(yo)


if __name__ == "__main__":
    main()
