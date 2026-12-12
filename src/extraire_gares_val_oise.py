"""
Liste des gares ferroviaires du Val-d'Oise (95) — RER, Transilien, TER —
extraite du GTFS IDFM complet data/GTFS/IDFM-gtfs.zip.

Gare = zone d'arrêt (parent_station) desservie par au moins une ligne de
route_type 2 (même méthode que isochrones_gares_SQY.ipynb), située dans une
commune du Val-d'Oise. Contours des communes : geo.api.gouv.fr (découpage
officiel à jour, plus complet que data/decoupage_agglo_IDFM.csv).

Sorties (data/Liste_gares_Val_Oise/) :
    gares_val_oise.csv      : une ligne par gare (nom, commune, lignes, coordonnées)
    gares_val_oise.geojson  : idem, en points (EPSG:4326)

Usage :
    env/bin/python -m src.extraire_gares_val_oise
"""

import argparse
import os
import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pcsv
import requests

BASE_DIR = Path(__file__).resolve().parent.parent

GTFS_IDFM_DEFAUT = BASE_DIR / "data" / "GTFS" / "IDFM-gtfs.zip"
SORTIE_DIR_DEFAUT = BASE_DIR / "data" / "Liste_gares_Val_Oise"
CODE_DEPARTEMENT = "95"
URL_COMMUNES = (
    "https://geo.api.gouv.fr/departements/{dep}/communes"
    "?fields=nom,code&format=geojson&geometry=contour"
)
RER = {"A", "B", "C", "D", "E"}


def communes_departement(dep=CODE_DEPARTEMENT):
    r = requests.get(URL_COMMUNES.format(dep=dep), timeout=60)
    r.raise_for_status()
    communes = gpd.GeoDataFrame.from_features(r.json()["features"], crs="EPSG:4326")
    return communes.rename(columns={"code": "code_insee", "nom": "commune"})[["code_insee", "commune", "geometry"]]


def libelle_ligne(route_short_name):
    if route_short_name == "TER":
        return "TER"
    if route_short_name in RER:
        return f"RER {route_short_name}"
    return f"Transilien {route_short_name}"


def gares_ferroviaires(gtfs_path, territoire):
    with zipfile.ZipFile(gtfs_path) as z:
        routes = pd.read_csv(z.open("routes.txt"), dtype=str)
        routes = routes[routes.route_type == "2"]
        trips = pd.read_csv(z.open("trips.txt"), dtype=str, usecols=["route_id", "trip_id"])
        trips = trips[trips.route_id.isin(routes.route_id)]
        # stop_times (~1,2 Go) lu en deux colonnes seulement
        st = pcsv.read_csv(
            z.open("stop_times.txt"),
            convert_options=pcsv.ConvertOptions(
                include_columns=["trip_id", "stop_id"],
                column_types={"trip_id": pa.string(), "stop_id": pa.string()},
            ),
        )
        stops = pd.read_csv(z.open("stops.txt"), dtype=str)

    st = st.filter(pc.is_in(st["trip_id"], value_set=pa.array(trips.trip_id.unique())))
    desserte = (
        st.to_pandas()
        .drop_duplicates()
        .merge(trips, on="trip_id")[["stop_id", "route_id"]]
        .drop_duplicates()
        .merge(routes[["route_id", "route_short_name"]], on="route_id")
        .merge(stops[["stop_id", "parent_station"]], on="stop_id")
    )
    desserte["ligne"] = desserte.route_short_name.map(libelle_ligne)
    lignes = desserte.groupby("parent_station").ligne.agg(lambda x: " / ".join(sorted(set(x))))

    gares = stops[stops.stop_id.isin(lignes.index)].copy()
    gares["lignes"] = gares.stop_id.map(lignes)
    gares = gpd.GeoDataFrame(
        gares[["stop_id", "stop_name", "lignes", "stop_lon", "stop_lat"]],
        geometry=gpd.points_from_xy(gares.stop_lon.astype(float), gares.stop_lat.astype(float)),
        crs="EPSG:4326",
    )
    gares = gpd.sjoin(gares, territoire, predicate="within").drop(columns="index_right")
    gares = gares.rename(columns={"stop_id": "id_zone_arret", "stop_name": "gare", "stop_lon": "lon", "stop_lat": "lat"})
    colonnes = ["gare", "commune", "code_insee", "lignes", "id_zone_arret", "lon", "lat", "geometry"]
    return gares[colonnes].sort_values(["gare", "commune"]).reset_index(drop=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--gtfs", default=str(GTFS_IDFM_DEFAUT))
    parser.add_argument("--sortie", default=str(SORTIE_DIR_DEFAUT), help="Dossier de sortie")
    args = parser.parse_args()

    communes = communes_departement()
    print(f"{len(communes)} communes dans le Val-d'Oise")
    gares = gares_ferroviaires(args.gtfs, communes)

    os.makedirs(args.sortie, exist_ok=True)
    gares.drop(columns="geometry").to_csv(os.path.join(args.sortie, "gares_val_oise.csv"), index=False)
    gares.to_file(os.path.join(args.sortie, "gares_val_oise.geojson"), driver="GeoJSON")
    print(f"✓ {len(gares)} gares enregistrées dans {args.sortie}")
