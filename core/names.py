"""Normalización compartida de nombres de autores/personas.

Helper puro (sin I/O ni dependencias del proyecto) usado por generación de
perfiles y por la resolución de perfiles en core.query.
"""

from __future__ import annotations

import re
import unicodedata

#: Partículas que no distinguen a un autor de otro.
PARTICULAS = {"von", "de", "del", "la", "el", "y", "van", "der", "los", "las"}


def normalizar_autor(nombre: str) -> str:
    """Normaliza un nombre de persona para comparación (nunca para mostrar).

    Pasa a minúsculas, elimina tildes, descarta iniciales medias y partículas,
    y colapsa espacios, de modo que "Murray N. Rothbard" y "Murray Rothbard"
    comparen igual, igual que "Ludwig von Mises" y "Ludwig Mises".
    """
    if not nombre:
        return ""
    n = unicodedata.normalize("NFKD", nombre.lower())
    n = n.encode("ASCII", "ignore").decode("utf-8")
    n = re.sub(r"\b[a-z]\.(?=\s|$)|\b[a-z]\b", " ", n)
    n = " ".join(word for word in n.split() if word not in PARTICULAS)
    return re.sub(r"\s+", " ", n).strip()
