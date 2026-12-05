from app import db
from app.models.business import Business


def test_view_settings(client, app):
    """Test accessing the settings page."""
    res = client.get("/settings")
    assert res.status_code == 200
    assert b"Seller &amp; Business Profile" in res.data or b"Seller & Business Profile" in res.data
    assert b"A K Dharia &amp; Co." in res.data or b"A K Dharia & Co." in res.data


def test_update_seller_name_and_details(client, app):
    """Test changing seller name and verifying persistence."""
    res = client.post("/settings", data={
        "name": "Bharat Machinery & Tools Co.",
        "gstin": "27BBBBB1111B1Z9",
        "state": "Maharashtra",
        "phone": "9988776655",
        "email": "contact@bharattools.com",
        "address": "GIDC Estate, Plot 14, Mumbai"
    }, follow_redirects=True)

    assert res.status_code == 200
    assert b"Bharat Machinery &amp; Tools Co." in res.data or b"Bharat Machinery & Tools Co." in res.data

    with app.app_context():
        biz = Business.query.first()
        assert biz is not None
        assert biz.name == "Bharat Machinery & Tools Co."
        assert biz.gstin == "27BBBBB1111B1Z9"

    # Verify home page header reflects the new seller name
    home_res = client.get("/")
    assert home_res.status_code == 200
    assert b"Bharat Machinery &amp; Tools Co." in home_res.data or b"Bharat Machinery & Tools Co." in home_res.data
