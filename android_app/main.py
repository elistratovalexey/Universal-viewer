__version__ = "1.6.0"

from uvk import config
config.APP_VERSION = __version__

from uvk.app import ViewerApp

if __name__ == "__main__":
    ViewerApp().run()
