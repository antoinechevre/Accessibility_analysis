"""
Extrait du GTFS IDFM complet (data/GTFS/IDFM-gtfs.zip) le sous-GTFS utile
au Val-d'Oise (CD95) : tous les trajets ayant au moins un arrêt dans le
département, conservés en entier (gtfs_kit restrict_to_area). On garde donc
les Transilien (H, J, L...), RER (A, C, D), TER et bus qui desservent le 95,
y compris leur partie hors département (ex. jusqu'à Paris Nord / Saint-Lazare).

Sortie : data/GTFS_agrege/CD95.zip, utilisé par
index_accessibility_notebook_CD95_1km.ipynb.

Fournit aussi decoupage_departement(), qui écrit le découpage communal du
département (geo.api.gouv.fr) au format decoupage_agglo.csv (id, code_insee,
nom_commune, coordinates, geojson) : pour CD95, le territoire d'étude est le
département, pas l'emprise des arrêts du GTFS (qui irait jusqu'à Paris).

Usage :
    env/bin/python -m src.extraire_gtfs_cd95
"""

import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.extraire_gares_val_oise import communes_departement
from src.utils import charger_gtfs

BASE_DIR = Path(__file__).resolve().parent.parent

CODE_DEPARTEMENT = "95"
GTFS_ENTREE_DEFAUT = BASE_DIR / "data" / "GTFS" / "IDFM-gtfs.zip"
SORTIE_DEFAUT = BASE_DIR / "data" / "GTFS_agrege" / "CD95.zip"


def decoupage_departement(output_path, dep=CODE_DEPARTEMENT):
    """Écrit (et renvoie) le découpage communal du département au format decoupage_agglo.csv."""
    r = requests.get(
        f"https://geo.api.gouv.fr/departements/{dep}/communes",
        params={"fields": "nom,code,centre,contour", "format": "json"},
        timeout=60,
    )
    r.raise_for_status()
    lignes = [
        {
            "code_insee": c["code"],
            "nom_commune": c["nom"],
            "coordinates": f"{c['centre']['coordinates'][1]:.3f},{c['centre']['coordinates'][0]:.3f}",
            "geojson": json.dumps(c["contour"], separators=(",", ":")),
        }
        for c in r.json()
    ]
    decoupage = pd.DataFrame(lignes).sort_values("nom_commune").reset_index(drop=True)
    decoupage.insert(0, "id", range(1, len(decoupage) + 1))
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    decoupage.to_csv(output_path, index=False)
    print(f"✓ {len(decoupage)} commune(s) du département {dep} écrite(s) dans {output_path}")
    return decoupage


def extraire_gtfs_departement_trajets(chemin_zip_entree, chemin_zip_sortie, dep=CODE_DEPARTEMENT):
    """Écrit le sous-GTFS des trajets passant par au moins un arrêt du département."""
    territoire = communes_departement(dep)[["geometry"]]

    # charger_gtfs() peut réécrire le zip en place : on travaille sur une copie.
    with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
        chemin_tmp = tmp.name
    shutil.copy(chemin_zip_entree, chemin_tmp)
    try:
        feed = charger_gtfs(chemin_tmp)
        print(f"  {len(feed.trips)} trip(s), {len(feed.routes)} ligne(s) avant filtrage")
        feed_dep = feed.restrict_to_area(territoire)
        types = feed_dep.routes.route_type.value_counts().to_dict()
        print(
            f"  → {len(feed_dep.trips)} trip(s), {len(feed_dep.routes)} ligne(s) "
            f"(route_type : {types}), {len(feed_dep.agency)} agence(s)"
        )
        os.makedirs(os.path.dirname(chemin_zip_sortie), exist_ok=True)
        feed_dep.to_file(chemin_zip_sortie)
        print(f"✓ GTFS {dep} enregistré dans : {chemin_zip_sortie}")
    finally:
        os.unlink(chemin_tmp)
    return feed_dep


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--gtfs", default=str(GTFS_ENTREE_DEFAUT))
    parser.add_argument("--sortie", default=str(SORTIE_DEFAUT))
    args = parser.parse_args()
    extraire_gtfs_departement_trajets(args.gtfs, args.sortie)
