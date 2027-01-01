#!/usr/bin/env python3
"""
Script para corregir tipos de ítems en la cola basándose en Wikidata.
Si Wikidata dice que es una persona (P31: Q5), cambiar a 'autor'.
"""

import json
from pathlib import Path

def corregir_tipos():
    queue_file = Path("_meta/queue.md")
    if not queue_file.exists():
        print("No hay cola")
        return
    
    # Leer caché de Wikidata
    cache_dir = Path("_meta/verification_cache")
    if not cache_dir.exists():
        print("No hay caché de verificación")
        return
    
    # Cargar index.json para mapear query -> qid
    index_file = cache_dir / "index.json"
    if not index_file.exists():
        print("No hay index.json")
        return
    
    with open(index_file) as f:
        cache_index = json.load(f)
    
    # Cargar entidades de Wikidata para verificar si son personas
    personas_qids = set()
    for cache_file in cache_dir.glob("*_entity.json"):
        try:
            with open(cache_file) as f:
                data = json.load(f)
            # Verificar si tiene P31: Q5 (persona)
            statements = data.get("statements", {})
            if "P31" in statements:
                for stmt in statements["P31"]:
                    value = stmt.get("value", {})
                    if isinstance(value, dict) and value.get("content") == "Q5":
                        personas_qids.add(data.get("id"))
        except:
            continue
    
    print(f"Encontradas {len(personas_qids)} personas en caché de Wikidata")
    
    # Leer cola y corregir tipos
    lines = queue_file.read_text().splitlines()
    cambios = 0
    
    for i, line in enumerate(lines):
        if line.startswith("- [") and "] [" in line:
            # Parsear línea de cola
            for qid in personas_qids:
                if qid and qid in line:
                    # Verificar si es tipo concepto
                    if "] [concepto]" in line:
                        # Reemplazar con autor
                        lines[i] = line.replace("] [concepto]", "] [autor]")
                        cambios += 1
                        print(f"Corregido: {line} → {lines[i]}")
                    break
    
    if cambios > 0:
        queue_file.write_text("\n".join(lines) + "\n")
        print(f"\n✓ Corregidos {cambios} ítems de 'concepto' a 'autor'")
    else:
        print("\nNo se encontraron ítems para corregir")

if __name__ == "__main__":
    corregir_tipos()
