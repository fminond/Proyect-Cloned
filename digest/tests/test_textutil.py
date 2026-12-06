from src.textutil import html_to_text


def test_html_to_text_strips_tags_scripts_styles_and_images():
    html = (
        "<style>p{color:red}</style><script>alert(1)</script>"
        "<p>Hola   <b>mundo</b></p><img src='http://t/pixel.gif'><p>chau</p>"
    )
    assert html_to_text(html) == "Hola mundo\nchau"


def test_html_to_text_unescapes_entities():
    assert html_to_text("<p>a &amp; b</p>") == "a & b"
