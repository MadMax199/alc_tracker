class ResearchDashboardRouter:
    dashboard_app = "research_dashboard"
    dashboard_database = "dashboard"

    def db_for_read(self, model, **hints):
        if model._meta.app_label == self.dashboard_app:
            return self.dashboard_database
        return None

    def db_for_write(self, model, **hints):
        if model._meta.app_label == self.dashboard_app:
            return self.dashboard_database
        return None

    def allow_relation(self, obj1, obj2, **hints):
        if (
            obj1._meta.app_label == self.dashboard_app
            or obj2._meta.app_label == self.dashboard_app
        ):
            return False
        return None

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        if app_label == self.dashboard_app:
            return db == self.dashboard_database
        if db == self.dashboard_database:
            return False
        return None
