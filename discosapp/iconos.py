"""3 paquetes de iconos realistas para las unidades. Cada tipo se dibuja una vez (cuerpo + detalles) y cada estilo lo pinta distinto."""
from PySide6.QtGui import QIcon, QPixmap

# (cuerpo, detalles) en un lienzo de 64×64
FORMAS = {
    "USB": ('<rect x="22" y="4" width="20" height="16" rx="2"/><rect x="16" y="18" width="32" height="42" rx="9"/>',
            '<path d="M28 9v4M36 9v4M23 32h18"/><circle cx="32" cy="48" r="4"/>'),
    "Extraíble": ('<path d="M22 4h18l10 10v42a4 4 0 0 1-4 4H18a4 4 0 0 1-4-4V12a8 8 0 0 1 8-8z"/>',
                  '<path d="M24 9v9M31 9v9M38 9v9M22 44h20"/>'),
    "SSD NVMe": ('<rect x="3" y="20" width="58" height="24" rx="3"/>',
                 '<path d="M8 25v14"/><rect x="13" y="26" width="12" height="12" rx="1"/>'
                 '<rect x="29" y="26" width="12" height="12" rx="1"/><circle cx="54" cy="32" r="3"/>'),
    "SSD": ('<rect x="6" y="10" width="52" height="44" rx="6"/>',
            '<rect x="14" y="18" width="36" height="16" rx="2"/><path d="M14 44h22"/><circle cx="48" cy="44" r="2"/>'),
    "Disco duro": ('<rect x="10" y="4" width="44" height="56" rx="6"/>',
                   '<circle cx="32" cy="27" r="14"/><circle cx="32" cy="27" r="3"/><path d="M46 52 36 36"/>'
                   '<circle cx="16" cy="54" r="1"/><circle cx="48" cy="10" r="1"/>'),
    "CD/DVD": ('<circle cx="32" cy="32" r="28"/>',
               '<circle cx="32" cy="32" r="8"/><path d="M32 13a19 19 0 0 1 19 19M32 19a13 13 0 0 1 13 13"/>'),
}
# Color propio de cada tipo
COLOR_TIPO = {"USB": "#f97316", "Extraíble": "#3b82f6", "SSD NVMe": "#10b981", "SSD": "#8b5cf6",
              "Disco duro": "#64748b", "CD/DVD": "#eab308"}
ESTILOS = ["Realista", "Metálico", "Carbono"]
SOMBRA = '<ellipse cx="34" cy="61" rx="24" ry="2.5" fill="#000" opacity=".3"/>'
BRILLO = ('<linearGradient id="b" x1="0" y1="0" x2="0.4" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".55"/>'
          '<stop offset=".45" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".35"/>'
          '</linearGradient>')


def svg(tipo, estilo, acento):
    """Los 3 estilos imitan objetos reales: sombra en el suelo, luz desde arriba a la izquierda y borde oscuro."""
    cuerpo, detalle = FORMAS.get(tipo, FORMAS["SSD"])
    propio = COLOR_TIPO.get(tipo, acento)
    if estilo == "Metálico":  # aluminio cepillado, sin color propio
        dibujo = ('<defs><linearGradient id="m" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f8fafc"/>'
                  '<stop offset=".35" stop-color="#cbd5e1"/><stop offset=".55" stop-color="#e2e8f0"/>'
                  '<stop offset="1" stop-color="#64748b"/></linearGradient>'
                  '<pattern id="r" width="64" height="2" patternUnits="userSpaceOnUse">'
                  '<path d="M0 .5h64" stroke="#fff" stroke-opacity=".25"/></pattern></defs>'
                  f'{SOMBRA}<g fill="url(#m)" stroke="#334155" stroke-width="1.2">{cuerpo}</g>'
                  f'<g fill="url(#r)">{cuerpo}</g>'
                  f'<g fill="none" stroke="#fff" stroke-opacity=".9" stroke-width="2.4" transform="translate(.6 .6)">{detalle}</g>'
                  f'<g fill="none" stroke="#475569" stroke-width="2.4">{detalle}</g>')
    elif estilo == "Carbono":  # cuerpo negro brillante con los detalles encendidos en el color del tipo
        dibujo = ('<defs><linearGradient id="c" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#4b5563"/>'
                  '<stop offset=".5" stop-color="#1f2937"/><stop offset="1" stop-color="#030712"/></linearGradient>'
                  f'{BRILLO}<filter id="f"><feGaussianBlur stdDeviation="1.6"/></filter></defs>'
                  f'{SOMBRA}<g fill="url(#c)" stroke="#000" stroke-width="1.2">{cuerpo}</g>'
                  f'<g fill="url(#b)" opacity=".6">{cuerpo}</g>'
                  f'<g fill="none" stroke="{propio}" stroke-width="3.4" filter="url(#f)">{detalle}</g>'
                  f'<g fill="none" stroke="{propio}" stroke-width="2">{detalle}</g>')
    else:  # Realista: plástico del color del tipo con brillo
        dibujo = (f'<defs>{BRILLO}</defs>{SOMBRA}'
                  f'<g fill="{propio}" stroke="#000" stroke-opacity=".35" stroke-width="1.2">{cuerpo}</g>'
                  f'<g fill="url(#b)">{cuerpo}</g>'
                  f'<g fill="none" stroke="#fff" stroke-opacity=".85" stroke-width="2.4">{detalle}</g>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="128" height="128" '
            f'stroke-linecap="round" stroke-linejoin="round">{dibujo}</svg>')


def icono(tipo, estilo, acento):
    pix = QPixmap()
    pix.loadFromData(svg(tipo, estilo, acento).encode(), "SVG")
    return QIcon(pix)
