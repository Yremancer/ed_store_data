from pathlib import Path
from zipfile import ZipFile

import yaml
from superset.app import create_app
from superset.extensions import appbuilder
from superset.utils.core import override_user
from superset.utils.database import get_or_create_db
from superset_config import settings

from exceptions import AdminCreationError
from superset import db


def import_sales_dashboard(database_uuid: str) -> None:
    from superset.commands.dashboard.importers.v1 import ImportDashboardsCommand
    from superset.commands.importers.v1.utils import get_contents_from_bundle
    from superset.models.dashboard import Dashboard

    if db.session.query(Dashboard.id).filter_by(slug="jewelry-sales").first():
        return

    with ZipFile(Path(__file__).with_name("jewelry-sales.zip")) as bundle:
        contents = get_contents_from_bundle(bundle)

    for name, content in contents.items():
        if name.startswith("databases/"):
            config = yaml.safe_load(content)
            config["uuid"] = database_uuid
        elif name.startswith("datasets/"):
            config = yaml.safe_load(content)
            config["database_uuid"] = database_uuid
            config["schema"] = settings.CLICKHOUSE_DB
        else:
            continue
        contents[name] = yaml.safe_dump(config, allow_unicode=True)

    ImportDashboardsCommand(contents).run()


def main() -> None:
    clickhouse_uri = settings.clickhouse_url.render_as_string(hide_password=False)

    app = create_app()
    with app.app_context():
        security = appbuilder.sm
        username = settings.SUPERSET_ADMIN_USER
        admin = security.find_user(username=username)
        if admin is None:
            admin = security.add_user(
                username=username,
                first_name=settings.SUPERSET_ADMIN_FIRST_NAME,
                last_name=settings.SUPERSET_ADMIN_LAST_NAME,
                email=settings.SUPERSET_ADMIN_EMAIL,
                role=security.find_role(app.config["AUTH_ROLE_ADMIN"]),
                password=settings.SUPERSET_ADMIN_PASSWORD.get_secret_value(),
            )
            if not admin:
                raise AdminCreationError(
                    f"Could not create the Superset administrator {username!r}"
                )

        connection = get_or_create_db("ClickHouse", clickhouse_uri)
        connection.expose_in_sqllab = True
        db.session.commit()

        with override_user(admin):
            import_sales_dashboard(str(connection.uuid))


if __name__ == "__main__":
    main()
