"""The app as a module variable, for hosts such as Vercel that cannot call a factory."""

from affordly.main import create_app

app = create_app()
