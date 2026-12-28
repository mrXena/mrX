"""Git and local source package management for mrX."""

from framework.plugin import ApplicationServices, Plugin
from .package import PackageCommand


def create_plugin(services: ApplicationServices) -> Plugin:
    del services
    return Plugin(
        name="package",
        version="1.0.0",
        description="Manage source packages",
        commands=(PackageCommand(),),
    )
