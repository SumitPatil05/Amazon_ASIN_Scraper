# main.py
from fastapi import FastAPI, UploadFile, File, Request, HTTPException, status
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
import pandas as pd
import uuid
import os

from scraper import scrape_asin_list

app = FastAPI()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

static_dir = os.path.join(BASE_DIR, "static")
if not os.path.exists(static_dir):
    os.makedirs(static_dir, exist_ok=True)

app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/scrape")
async def scrape_endpoint(file: UploadFile = File(...)):
    """
    Expects an Excel file with a column named 'ASIN'.
    Returns an Excel file with scraped data.
    """
    try:
        contents = await file.read()
        df = pd.read_excel(bytes(contents))
    except Exception as e:
        # File not an Excel / corrupted / wrong format
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not read the uploaded file as Excel: {e}",
        )

    if "ASIN" not in df.columns:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Excel must contain a column named 'ASIN'.",
        )

    asin_list = df["ASIN"].astype(str).tolist()

    result_df = scrape_asin_list(asin_list)

    output_filename = f"scraped_{uuid.uuid4().hex}.xlsx"
    output_path = os.path.join(BASE_DIR, output_filename)
    result_df.to_excel(output_path, index=False)

    return FileResponse(
        output_path,
        filename="amazon_products_scraped.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
