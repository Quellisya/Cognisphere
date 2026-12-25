"""Stable recipe contract; data choice, not a mastery or discipline classifier."""
from hashlib import sha256
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

VisualType=Literal["temperate-coast","rocky-highland","wetland-archipelago","arid-sandstone","polar-ice","volcanic-geothermal"]
TYPES={"temperate-coast":"温带滨海","rocky-highland":"岩谷高地","wetland-archipelago":"湿地群岛",
       "arid-sandstone":"干旱沙岩","polar-ice":"冰雪高纬","volcanic-geothermal":"火山地热"}
DEFAULT="temperate-coast"

class Recipe(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    version:Literal[1]
    visualType:VisualType
    seed:int=Field(ge=0,le=4294967295)

def recipe(uid,typ=DEFAULT):
    return dict(version=1,visualType=typ,seed=int.from_bytes(sha256(("cognisphere:planet-env:1:"+uid).encode()).digest()[:4],"big"))

def types():
    return [dict(key=k,label=v) for k,v in TYPES.items()]

def describe(body):
    typ=body.get("visualType") or DEFAULT
    return dict(planetId=body["id"],visualType=typ,environmentRecipe=body.get("environmentRecipe") or recipe(body["id"],typ),
                legacy=not body.get("environmentRecipe"),types=types())
