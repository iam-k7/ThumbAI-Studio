from ui.streamlit_app import asset_url


def test_build_asset_url_preserves_absolute_backend_path():
    assert asset_url("/outputs/thumbnails/test.jpg").endswith("/outputs/thumbnails/test.jpg")


def test_build_asset_url_handles_missing_leading_slash():
    assert asset_url("outputs/thumbnails/test.jpg").endswith("/outputs/thumbnails/test.jpg")
