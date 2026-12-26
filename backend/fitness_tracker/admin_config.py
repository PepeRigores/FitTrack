from django.contrib.admin.apps import AdminConfig


class FitTrackAdminConfig(AdminConfig):
    default_site = 'fitness_tracker.site.SuperuserSite'
