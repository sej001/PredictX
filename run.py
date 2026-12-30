from web import create_app


app = create_app({
    "ENABLE_ERROR_PREVIEW": True
})


if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )