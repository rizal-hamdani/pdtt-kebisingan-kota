from fastapi import FastAPI

app = FastAPI(title="API Klasifikasi Kebisingan Kota")


@app.get("/")
def root():
    return {"status": "ok", "message": "API klasifikasi kebisingan kota berjalan"}
