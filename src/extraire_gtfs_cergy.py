"""
Extrait le réseau de bus de Cergy-Pontoise (agence "Cergy-Pontoise
Confluence", agency_id "IDFM:1082" dans agency.txt) depuis le GTFS IDFM
complet data/GTFS/IDFM-gtfs.zip, et l'enregistre dans
data/GTFS_agrege/Cergy.zip.

Réutilise src/extraire_gtfs_agence.py (même logique que l'extraction SQY :
fichier source copié en temp avant chargement, puis
gtfs_kit.Feed.restrict_to_agencies). Comme pour SQY, le GTFS extrait ne
contient que les bus de l'agence — pas les RER A / Transilien J/L.

L'agency_id n'est pas garanti stable d'un export IDFM à l'autre : si l'id
par défaut est introuvable, le script cherche l'agence par son nom.

Usage :
    env/bin/python -m src.extraire_gtfs_cergy
    env/bin/python src/extraire_gtfs_cergy.py --sortie data/GTFS_agrege/Cergy.zip
"""

import argparse
import os
import sys
import zipfile
from pathlib import Path

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.extraire_gtfs_agence import extraire_gtfs_agence

BASE_DIR = Path(__file__).resolve().parent.parent

GTFS_ENTREE_DEFAUT = "IDFM-gtfs.zip"
AGENCY_ID_DEFAUT = "IDFM:1082"
NOM_AGENCE = "Cergy-Pontoise"
NOM_SORTIE_DEFAUT = "Cergy.zip"


def trouver_agency_id(chemin_zip, agency_id_defaut=AGENCY_ID_DEFAUT, nom=NOM_AGENCE):
    """Renvoie agency_id_defaut s'il existe, sinon l'id de l'agence dont le nom contient `nom`."""
    with zipfile.ZipFile(chemin_zip).open("agency.txt") as f:
        agences = pd.read_csv(f, dtype=str)

    if agency_id_defaut in agences["agency_id"].values:
        return agency_id_defaut

    candidats = agences[agences["agency_name"].str.contains(nom, case=False, na=False)]
    if len(candidats) != 1:
        raise ValueError(
            f"agency_id {agency_id_defaut!r} absent et {len(candidats)} agence(s) contenant {nom!r} :\n"
            f"{candidats[['agency_id', 'agency_name']].to_string(index=False)}"
        )
    agency_id = candidats["agency_id"].iloc[0]
    print(f"agency_id {agency_id_defaut!r} absent, utilisation de {agency_id!r} ({candidats['agency_name'].iloc[0]})")
    return agency_id


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--gtfs", default=GTFS_ENTREE_DEFAUT, help="Nom du fichier dans data/GTFS/")
    parser.add_argument("--sortie", default=None, help=f"Chemin du GTFS extrait (défaut : data/GTFS_agrege/{NOM_SORTIE_DEFAUT})")
    args = parser.parse_args()

    chemin_entree = os.path.join(BASE_DIR, "data", "GTFS", args.gtfs)
    chemin_sortie = args.sortie or os.path.join(BASE_DIR, "data", "GTFS_agrege", NOM_SORTIE_DEFAUT)

    agency_id = trouver_agency_id(chemin_entree)
    extraire_gtfs_agence(chemin_entree, agency_id, chemin_sortie)
