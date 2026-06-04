import os

from django.core.management.base import BaseCommand, CommandError

from api.services.openaq import OpenAQError, OpenAQImporter


class Command(BaseCommand):
    help = "Import real public sensor measurements from OpenAQ into the dashboard database."

    def add_arguments(self, parser):
        parser.add_argument(
            "--city",
            action="append",
            default=None,
            help="City to import. Can be provided multiple times.",
        )
        parser.add_argument(
            "--cities",
            nargs="+",
            default=None,
            help="Comma-separated cities to import, for example Detroit,Chicago,Houston.",
        )
        parser.add_argument("--country", default="US", help="OpenAQ country id, for example US.")
        parser.add_argument("--locations", type=int, default=3, help="Maximum locations to import.")
        parser.add_argument("--measurements", type=int, default=100, help="Measurements to import per sensor.")
        parser.add_argument(
            "--coordinates",
            default=None,
            help="Optional latitude,longitude center point for the OpenAQ search radius.",
        )
        parser.add_argument("--api-key", default=None, help="OpenAQ API key. Defaults to OPENAQ_API_KEY.")

    def handle(self, *args, **options):
        api_key = options["api_key"] or os.getenv("OPENAQ_API_KEY")
        cities = self._parse_cities(options)
        try:
            importer = OpenAQImporter(api_key=api_key)
            if len(cities) == 1:
                summary = importer.import_city(
                    city=cities[0],
                    country=options["country"],
                    limit=options["locations"],
                    measurements_per_sensor=options["measurements"],
                    coordinates=options["coordinates"],
                )
            else:
                if options["coordinates"]:
                    raise CommandError("--coordinates can only be used with a single --city.")
                summary = importer.import_cities(
                    cities=cities,
                    country=options["country"],
                    limit=options["locations"],
                    measurements_per_sensor=options["measurements"],
                )
        except OpenAQError as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(
            self.style.SUCCESS(
                "Imported OpenAQ data: "
                f"{summary['facilities']} facilities, "
                f"{summary['assets']} assets, "
                f"{summary['readings']} new readings."
            )
        )

    def _parse_cities(self, options):
        cities = []
        if options["cities"]:
            cities.extend(city.strip() for city in " ".join(options["cities"]).split(","))
        if options["city"]:
            cities.extend(options["city"])
        return [city for city in cities if city] or ["Detroit"]
