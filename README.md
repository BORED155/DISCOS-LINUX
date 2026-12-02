# Discos

Espacio libre de las unidades conectadas (Linux), con barras animadas, mapa de particiones, salud del disco (udisks) y ventana flotante. Incluye modo básico (tkinter) y completo (PySide6).

```bash
python3 -m venv .venv && .venv/bin/pip install -e .
.venv/bin/discos
```

Pruebas: `.venv/bin/python -m pytest`

## Instalador
Descarga `discos_<versión>_amd64.deb` de **Releases** e instálalo con doble clic o:

```bash
sudo apt install ./discos_1.0.0_amd64.deb
```

Queda en el menú como «Discos». Se desinstala con `sudo apt remove discos`.
GitHub Actions lo arma (`.github/workflows/linux.yml`) al subir una etiqueta `v*`.
