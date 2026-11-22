def make_qr_image(url: str, size: int):
    """Square white-background QR as a PIL image, scaled to `size` pixels."""
    import qrcode
    from PIL import Image
    qr = qrcode.QRCode(border=2, box_size=10, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    return img.resize((size, size), Image.NEAREST)
