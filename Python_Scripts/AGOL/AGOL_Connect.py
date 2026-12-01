import requests
import os
import sys
import datetime
import pytz
from arcgis.gis import GIS
from arcgis import features
from arcgis.features import FeatureLayerCollection
from dotenv import load_dotenv

load_dotenv()
username = os.getenv('AGOL_USER', '')
password = os.getenv('AGOL_PW', '')

def create_layer(title, dataurl):
    gis = GIS(url="https://governmentofbc.maps.arcgis.com/", username=username, password=password)
    add_layer = gis.content.add(item_properties={'title':title}, data=dataurl)
    publish_layer = add_layer.publish()
    
def overwrite_layer(layerid, dataurl):
    gis = GIS(url="https://governmentofbc.maps.arcgis.com/", username=username, password=password)
    existing_layer = gis.content.get(layerid)
    update_layer = FeatureLayerCollection.fromitem(existing_layer)
    update_layer.manager.overwrite(dataurl)
    
def overwrite_layer_export_allowed(layerid, dataurl):
    gis = GIS(url="https://governmentofbc.maps.arcgis.com/", username=username, password=password)
    existing_layer = gis.content.get(layerid)
    existing_layer_d = existing_layer.layers[0]
    update_layer = FeatureLayerCollection.fromitem(existing_layer)
    update_dict_cap = {
                    'capabilities':'Query,Extract' 
                  }
    update_dict_fields = {'fields' : dict(existing_layer_d.manager.properties)['fields']}
    update_layer.manager.overwrite(dataurl)
    update_layer.manager.update_definition(update_dict_cap)
    existing_layer_d.manager.update_definition(update_dict_fields)

def update_layer_title(layerid, title):
    gis = GIS(url="https://governmentofbc.maps.arcgis.com/", username=username, password=password)
    existing_layer = gis.content.get(layerid)
    existing_layer.update(item_properties={"title": title})

def get_layer(layerid):
    gis = GIS(url="https://governmentofbc.maps.arcgis.com/", username=username, password=password)
    existing_layer = gis.content.get(layerid).layers[0]
    return existing_layer
    
def delete_all_features(existing_layer):
    existing_layer.delete_features(where="1=1")

def add_new_feature(dictionary, existing_layer):
    existing_layer.edit_features(adds=[dictionary])
