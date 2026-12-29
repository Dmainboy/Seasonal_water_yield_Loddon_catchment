import netCDF4 as nc
import numpy as np
import os
import xarray as xr
import arcpy

# Folder with precipitation files

root = r'N:/ArcGIS/Projects/PlayingWithNC/Precipitation'
print(root)

# Create list of files in root

in_ncs = [nc for nc in os.listdir(root) if nc.endswith('.nc')]

# print list of files 

in_ncs

# pass number of days in month

in_ncs = [f"chess-met_precip_gb_1km_daily_2015{month:02d}01-2015{month:02d}28.nc" if month == 2 else
          f"chess-met_precip_gb_1km_daily_2015{month:02d}01-2015{month:02d}30.nc" if month in [4, 6, 9, 11] else
          f"chess-met_precip_gb_1km_daily_2015{month:02d}01-2015{month:02d}31.nc"
          for month in range(1, 13)]

# Bounding box (example values, replace with your actual bounding box)
lat_min, lat_max = 130000, 190000  # Latitude range in BNG coordinates
lon_min, lon_max = 400000, 550000  # Longitude range in BNG coordinates

# Loop through each netCDF file in the list
for month, nc_file in enumerate(in_ncs, start=1):
    in_file = os.path.join(root, nc_file)
    print(f"Processing file: {in_file}")

    # Open the netCDF file
    dataset = nc.Dataset(in_file, 'r')
    
    # Assume the daily precipitation variable is named 'precip', daily precip is stored as mm/s
    # 1 kg m-2 = 1 mm -> o convert this to mm/day, multiply by the number of seconds in a day
    daily_precip = dataset.variables['precip'][:] * 86400  #######################

    # Sum the daily precipitation to get monthly precipitation
    monthly_precip = np.sum(daily_precip, axis=0)
    
    # Convert from kg/m²/s to mm/hr
    #monthly_precip_mm_hr = monthly_precip * 3600
    
    # Extract y and x
    lats = dataset.variables['y'][:]
    lons = dataset.variables['x'][:]
    
    # Create a mask for the bounding box
    lat_mask = (lats >= lat_min) & (lats <= lat_max)
    lon_mask = (lons >= lon_min) & (lons <= lon_max)
    
    # Apply the mask to get the subregion
    lat_indices = np.where(lat_mask)[0]
    lon_indices = np.where(lon_mask)[0]

    # Subset the monthly precipitation data based on the bounding box
    if len(lat_indices) == 0 or len(lon_indices) == 0:
        print(f"No data in bounding box for file: {in_file}")
        continue  # Skip this file if there is no data within the bounding box
    
    # pass monthly_precip(mm/day units) to yield monthly total in mm
    monthly_precip_bbox = monthly_precip[lat_indices.min():lat_indices.max()+1,
                                         lon_indices.min():lon_indices.max()+1] #monthly_precip_mm_hr
    
   
    print(f"monthly_precip_bbox shape: {monthly_precip_bbox.shape}")

    # Fill masked values with NaN
    if np.ma.is_masked(monthly_precip_bbox):
        monthly_precip_bbox = monthly_precip_bbox.filled(np.nan)

    # Define the output GeoTIFF file name
    output_tiff = os.path.join(root, f"CHESS_met_precip_2015_{month:02d}.tif")

    # Create the spatial reference for BNG
    spatial_ref = arcpy.SpatialReference(27700)

    # Get the cell size (assuming uniform grid)
    cell_size_x = (lons[1] - lons[0]) if len(lons) > 1 else 1
    cell_size_y = (lats[1] - lats[0]) if len(lats) > 1 else 1

    # Define the lower-left corner of the grid
    lower_left_x = lon_min   #lons[lon_indices.min()] lon_min
    lower_left_y = lat_min   #lats[lat_indices.min()] lat_min
    
    # Create the output raster
    try:
        raster = arcpy.NumPyArrayToRaster(
            monthly_precip_bbox,
            arcpy.Point(lower_left_x, lower_left_y),
            cell_size_x,
            cell_size_y,
            value_to_nodata=np.nan  # Change if you have a specific NoData value
        )
        raster.save(output_tiff)

        # Define the spatial reference
        arcpy.DefineProjection_management(output_tiff, spatial_ref)

        print(f"Saved aggregated monthly data to {output_tiff}")
    except ValueError as e:
        print(f"Error processing file {in_file}: {e}")
    
    # Close the dataset
    dataset.close()
