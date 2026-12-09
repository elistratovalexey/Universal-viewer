import io


class AndroidPdf:
    """Рендер страниц системным android.graphics.pdf.PdfRenderer -> PNG bytes."""

    def __init__(self):
        from jnius import autoclass
        self.JFile = autoclass("java.io.File")
        self.PFD = autoclass("android.os.ParcelFileDescriptor")
        self.Renderer = autoclass("android.graphics.pdf.PdfRenderer")
        self.Page = autoclass("android.graphics.pdf.PdfRenderer$Page")
        self.Bitmap = autoclass("android.graphics.Bitmap")
        self.Config = autoclass("android.graphics.Bitmap$Config")
        self.Format = autoclass("android.graphics.Bitmap$CompressFormat")
        self.BAOS = autoclass("java.io.ByteArrayOutputStream")
        self.Color = autoclass("android.graphics.Color")
        self.path = None
        self.renderer = None
        self.pfd = None

    def open(self, path):
        if self.path == path and self.renderer is not None:
            return
        self.close()
        self.pfd = self.PFD.open(self.JFile(path), self.PFD.MODE_READ_ONLY)
        self.renderer = self.Renderer(self.pfd)
        self.path = path

    def count(self, path):
        self.open(path)
        return self.renderer.getPageCount()

    def page_bytes(self, path, index, target_w):
        self.open(path)
        page = self.renderer.openPage(index)
        scale = float(target_w) / float(page.getWidth())
        w = max(1, int(page.getWidth() * scale))
        h = max(1, int(page.getHeight() * scale))
        bmp = self.Bitmap.createBitmap(w, h, self.Config.ARGB_8888)
        bmp.eraseColor(self.Color.WHITE)
        page.render(bmp, None, None, self.Page.RENDER_MODE_FOR_DISPLAY)
        page.close()
        stream = self.BAOS()
        bmp.compress(self.Format.PNG, 100, stream)
        bmp.recycle()
        data = bytes(stream.toByteArray())
        stream.close()
        return data

    def close(self):
        try:
            if self.renderer is not None:
                self.renderer.close()
            if self.pfd is not None:
                self.pfd.close()
        except Exception:
            pass
        self.renderer = None
        self.pfd = None
        self.path = None


class DesktopPdf:
    """Для отладки на ПК."""

    def __init__(self):
        import fitz
        self.fitz = fitz
        self.doc = None
        self.path = None

    def open(self, path):
        if self.path == path and self.doc is not None:
            return
        self.close()
        self.doc = self.fitz.open(path)
        self.path = path

    def count(self, path):
        self.open(path)
        return len(self.doc)

    def page_bytes(self, path, index, target_w):
        self.open(path)
        page = self.doc[index]
        z = float(target_w) / float(page.rect.width)
        return page.get_pixmap(matrix=self.fitz.Matrix(z, z)).tobytes("png")

    def close(self):
        if self.doc is not None:
            self.doc.close()
        self.doc = None
        self.path = None
