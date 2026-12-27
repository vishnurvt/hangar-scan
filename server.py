"""Single-process background queue. Each run has an independent download URL."""
from concurrent.futures import ThreadPoolExecutor
import json
import logging
import shutil
from typing import Literal
from uuid import uuid4, UUID

from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import numpy as np

from hardware import head, bracket
from main import ROOT, run
import preview

app = FastAPI(docs_url=None, redoc_url=None)
queue = ThreadPoolExecutor(max_workers=1)
runs = ROOT/"runs"
examples = {"block": ROOT/"examples/block.stl", "pipe": ROOT/"examples/pipe.stl",
            "aircraft": ROOT/"b787_10.stl"}
app.mount("/three", StaticFiles(directory=ROOT/"node_modules/three"))
app.mount("/web", StaticFiles(directory=ROOT/"web"))


@app.get("/")
def home():
    return FileResponse(ROOT/"web/index.html")


@app.get("/hangar")
def hangar():
    return FileResponse(ROOT/"Hangar_model.stl")


def process(folder, density):
    try:
        run(folder/"object.stl", folder/"scan.ply", density)
    except Exception:
        logging.exception("Scan failed")
        (folder/"failed").touch()


@app.post("/runs")
def submit(file: UploadFile | None = None, example: str | None = Form(None),
           density: Literal["low", "medium", "high"] = Form("high")):
    if (file is None) == (example is None) or (example is not None and example not in examples):
        raise HTTPException(400, "Choose one example or upload one STL.")
    if file and (not (file.filename or "").lower().endswith(".stl") or not file.size):
        raise HTTPException(400, "Choose a nonempty STL file.")
    key = uuid4()
    folder = runs/str(key)
    folder.mkdir(parents=True)
    if file:
        with (folder/"object.stl").open("xb") as output:
            shutil.copyfileobj(file.file,output)
    else:
        shutil.copyfile(examples[example], folder/"object.stl")
    queue.submit(process, folder, density)
    return {"id":str(key)}


@app.get("/reference.png")
def reference():
    return FileResponse(ROOT/"docs/aircraft.png")


@app.get("/runs/{key}")
def status(key: UUID):
    folder = runs/str(key)
    if not folder.is_dir():
        raise HTTPException(404,"Run unavailable")
    if (folder/"failed").exists():
        return {"status":"failed"}
    try:
        return json.loads((folder/"scan.json").read_text())
    except (FileNotFoundError,json.JSONDecodeError):
        return {"status":"queued"}


def geometry(mesh):
    return dict(vertices=mesh.triangles.reshape(-1,3).tolist(),
                colors=np.repeat(mesh.visual.face_colors[:,:3],3,axis=0).tolist())


@app.get("/runs/{key}/equipment")
def equipment(key: UUID):
    log = status(key)
    if log["status"] != "complete":
        raise HTTPException(409,"Run unfinished")
    return dict(head=geometry(head()), mounts=[
        geometry(bracket(np.array(s["display_pose"])[:3,3])) for s in log["stations"]])


@app.get("/runs/{key}/{asset}")
def download(key: UUID, asset: str):
    if asset == "preview.bin":
        log = status(key)
        if log["status"] != "complete":
            raise HTTPException(409,"Run unfinished")
        folder = runs/str(key)
        if not (folder/asset).exists():
            preview.build(folder,log)
        return FileResponse(folder/asset,media_type="application/octet-stream")
    if asset not in ("object.stl","scan.ply","scan.json") or status(key)["status"] != "complete":
        raise HTTPException(404,"Output unavailable")
    return FileResponse(runs/str(key)/asset,filename=asset)
