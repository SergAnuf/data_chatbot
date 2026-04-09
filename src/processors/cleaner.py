import pandas as pd
import geopandas as gpd

class DataCleaner:
    @staticmethod
    def clean_places_data(places_list: list) -> pd.DataFrame:
        """
        Converts the API JSON list into a pandas DataFrame and cleans it.
        """
        df = pd.DataFrame(places_list)
        if not df.empty and "geometry" in df.columns:
            # Extract lat/lng from the geometry dict
            df["lat"] = df["geometry"].apply(lambda x: x.get("location", {}).get("lat") if pd.notnull(x) else None)
            df["lng"] = df["geometry"].apply(lambda x: x.get("location", {}).get("lng") if pd.notnull(x) else None)
        return df

    @staticmethod
    def to_geodataframe(df: pd.DataFrame) -> gpd.GeoDataFrame:
        """
        Converts a DataFrame with lat/lng to a GeoDataFrame.
        """
        gdf = gpd.GeoDataFrame(
            df, geometry=gpd.points_from_xy(df.lng, df.lat), crs="EPSG:4326"
        )
        return gdf
