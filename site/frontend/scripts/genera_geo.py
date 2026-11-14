"""
Genera src/data/italia_geo.json (path SVG semplificati di regioni e province)
a partire dai GeoJSON dei limiti amministrativi ISTAT
(openpolis/geojson-italy: limits_IT_regions.geojson, limits_IT_provinces.geojson).

Uso:
    python -I genera_geo.py <cartella_con_i_geojson> <file_output.json>

Fonte dei confini: ISTAT, Confini delle unita' amministrative a fini statistici
(licenza CC BY 4.0). Rielaborazione openpolis, semplificata qui.
"""
import json
import math
import re
import sys
import unicodedata

TOL = 0.012          # tolleranza Douglas-Peucker in gradi (~1,3 km)
MIN_AREA = 0.0015    # gradi^2: scarta isolette/buchi piu' piccoli (~15 km^2)
LAT0 = 42.0          # latitudine di riferimento per la proiezione
SCALE = 100.0        # unita' SVG per grado
KX = math.cos(math.radians(LAT0))

# Nomi corretti (il GeoJSON ha caratteri corrotti in alcuni nomi)
REG_NOMI = {
    "01": "Piemonte", "02": "Valle d'Aosta", "03": "Lombardia",
    "04": "Trentino-Alto Adige", "05": "Veneto", "06": "Friuli-Venezia Giulia",
    "07": "Liguria", "08": "Emilia-Romagna", "09": "Toscana", "10": "Umbria",
    "11": "Marche", "12": "Lazio", "13": "Abruzzo", "14": "Molise",
    "15": "Campania", "16": "Puglia", "17": "Basilicata", "18": "Calabria",
    "19": "Sicilia", "20": "Sardegna",
}


def chiave(nome: str) -> str:
    """Stessa normalizzazione del frontend: minuscolo, senza accenti/apostrofi."""
    s = unicodedata.normalize("NFD", nome.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"['`’]", "", s)
    return re.sub(r"[-\s]+", " ", s).strip()


def proietta(lon, lat):
    return (lon * KX * SCALE, -lat * SCALE)


def area(anello):
    a = 0.0
    for i in range(len(anello) - 1):
        x1, y1 = anello[i]
        x2, y2 = anello[i + 1]
        a += x1 * y2 - x2 * y1
    return abs(a) / 2


def dp(punti, tol):
    """Douglas-Peucker iterativo."""
    n = len(punti)
    if n < 3:
        return punti
    tieni = [False] * n
    tieni[0] = tieni[-1] = True
    pila = [(0, n - 1)]
    while pila:
        i, j = pila.pop()
        (x1, y1), (x2, y2) = punti[i], punti[j]
        dx, dy = x2 - x1, y2 - y1
        norm = math.hypot(dx, dy)
        dmax, k = 0.0, -1
        for m in range(i + 1, j):
            x, y = punti[m]
            d = (math.hypot(x - x1, y - y1) if norm == 0
                 else abs(dy * x - dx * y + x2 * y1 - y2 * x1) / norm)
            if d > dmax:
                dmax, k = d, m
        if dmax > tol and k != -1:
            tieni[k] = True
            pila.append((i, k))
            pila.append((k, j))
    return [p for p, t in zip(punti, tieni) if t]


def anelli(geom):
    if geom["type"] == "Polygon":
        poligoni = [geom["coordinates"]]
    else:
        poligoni = geom["coordinates"]
    for poly in poligoni:
        for idx, anello in enumerate(poly):
            yield idx, anello


def path_e_bbox(geom):
    parti, xs, ys = [], [], []
    for idx, anello in anelli(geom):
        # area in gradi per scartare isolette/buchi minuscoli
        if area([(x, y) for x, y in anello]) < MIN_AREA:
            continue
        pts = [proietta(x, y) for x, y in anello]
        pts = dp(pts, TOL * SCALE)
        if len(pts) < 4:
            continue
        for x, y in pts:
            xs.append(x)
            ys.append(y)
        parti.append(
            "M" + "L".join(f"{x:.1f},{y:.1f}".replace(".0,", ",").replace(".0", "")
                           for x, y in pts[:-1]) + "Z"
        )
    bbox = [round(min(xs), 1), round(min(ys), 1), round(max(xs), 1), round(max(ys), 1)]
    return "".join(parti), bbox


def main(cartella, out):
    reg = json.load(open(f"{cartella}/limits_IT_regions.geojson", encoding="utf-8"))
    prov = json.load(open(f"{cartella}/limits_IT_provinces.geojson", encoding="utf-8"))

    regioni, tutti = [], []
    for f in reg["features"]:
        cod = f["properties"]["reg_istat_code"]
        nome = REG_NOMI[cod]
        d, bb = path_e_bbox(f["geometry"])
        regioni.append({"key": chiave(nome), "nome": nome, "d": d, "bbox": bb})
        tutti.append(bb)

    province = []
    for f in prov["features"]:
        p = f["properties"]
        nome_prov = p["prov_name"].replace("�", "")  # nome grezzo, mostrato solo se manca altro
        d, bb = path_e_bbox(f["geometry"])
        province.append({
            "sigla": p["prov_acr"],
            "nome": nome_prov,
            "reg": chiave(REG_NOMI[p["reg_istat_code"]]),
            "d": d,
            "bbox": bb,
        })

    vb = [min(b[0] for b in tutti), min(b[1] for b in tutti),
          max(b[2] for b in tutti), max(b[3] for b in tutti)]
    out_doc = {
        "fonte": "ISTAT - Confini delle unita' amministrative a fini statistici (CC BY 4.0), "
                 "rielaborazione openpolis/geojson-italy, semplificata",
        # formato SVG: x, y, larghezza, altezza
        "viewBox": [round(vb[0], 1), round(vb[1], 1),
                    round(vb[2] - vb[0], 1), round(vb[3] - vb[1], 1)],
        "regioni": regioni,
        "province": province,
    }
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(out_doc, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"regioni={len(regioni)} province={len(province)} viewBox={out_doc['viewBox']}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
