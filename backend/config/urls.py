from django.conf import settings
from django.contrib import admin
from django.http import FileResponse, Http404
from django.urls import include, path, re_path


def react_app(request):
    """Any page of the React app (/professors/5, /login, ...): the built index.html; React Router shows the page."""
    index = settings.FRONTEND_DIST / "index.html"
    if not index.is_file():
        raise Http404("The React app is not built. Locally run `npm run dev` in frontend/.")
    response = FileResponse(index.open("rb"), content_type="text/html")
    response["Cache-Control"] = "no-cache"  # a new deploy must reach students at once
    return response


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/", include("reviews.urls")),
    # Everything else belongs to the React app (production build served by Django)
    re_path(r"^(?!(?:api|admin|static)(?:/|$)).*$", react_app, name="react-app"),
]
