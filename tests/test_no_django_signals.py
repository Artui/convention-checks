from __future__ import annotations

import pytest

from convention_checks.no_django_signals import no_django_signals
from tests.conftest import Report

MODULES = [
    "django.dispatch",
    "django.db.models.signals",
    "django.core.signals",
    "django.contrib.auth.signals",
    "django.test.signals",
    "django.db.backends.signals",
]


@pytest.mark.parametrize("module", MODULES)
@pytest.mark.parametrize(
    "form",
    [
        "import {module}",
        "import {module} as s",
        "from {module} import thing",
        "from {module} import *",
        "from {parent} import {last}",
        "from {parent} import {last} as s",
        "def late():\n    from {module} import thing",
        "import importlib\nimportlib.import_module('{module}')",
        "__import__('{module}')",
        "from {top} import {second} as bound\nbound{tail}.connect",
        "import django\n{module}.thing",
    ],
)
def test_every_way_in_is_reported(report: Report, module: str, form: str) -> None:
    parent, _, last = module.rpartition(".")
    top, second, *tail = module.split(".")
    source = form.format(
        module=module,
        parent=parent,
        last=last,
        top=top,
        second=second,
        tail="".join(f".{part}" for part in tail),
    )
    lines = report(no_django_signals, {"shop/save.py": source + "\n"})
    assert f"uses {module}" in lines[0]
    assert "on the write path instead" in lines[0]
    assert "--exempt=shop/save.py" in lines[0]


@pytest.mark.parametrize(
    "source",
    [
        "from django.db import models\nmodels.signals.post_save.connect(f)",
        "from django.db import models as m\nm.signals.post_save.connect(f)",
        "import django.db.models\ndjango.db.models.signals.post_save.connect(f)",
        "import django.db.models as m\nm.signals.post_save.connect(f)",
        "from django.dispatch.dispatcher import Signal",
        "from django.contrib.auth import user_logged_in",
        "from django.contrib.auth import user_logged_out",
        "from django.contrib.auth import user_login_failed",
        "import_string('django.db.models.signals.post_save')",
    ],
)
def test_a_signal_reached_through_another_module(report: Report, source: str) -> None:
    lines = report(no_django_signals, {"a.py": source})
    assert [line.split(":")[1] for line in lines] == [str(len(source.splitlines()))]


def test_each_line_is_reported_once_in_order(report: Report) -> None:
    source = (
        "def late():\n"
        "    from django.dispatch import Signal, receiver\n"
        "from django.db.models import signals\n"
        "signals.post_save.connect(late)\n"
    )
    lines = report(no_django_signals, {"a.py": source})
    assert [line.split(":")[1] for line in lines] == ["2", "3"]


@pytest.mark.parametrize(
    "source",
    [
        "from celery import signals\nsignals.task_prerun.connect(f)",
        "from celery.signals import task_prerun",
        "from django_domain_events import receiver\n@receiver(Event)\ndef f(): ...",
        "from shop.signals import paid",
        "from . import signals",
        "from .dispatch import receiver",
        "from .django.dispatch import receiver",
        "other().django.dispatch",
        "from django.db import models\nmodels.Model.objects",
        "import django.dispatchers",
        "from django.contrib.auth import get_user_model",
        "signals.post_save\nother().signals",
        "import_module(name)\nimport_module()\nload('django.dispatch')\nload[0]('django.dispatch')",
        "NAME = 'django.dispatch'",
    ],
)
def test_what_is_not_a_django_signal(report: Report, source: str) -> None:
    assert report(no_django_signals, {"a.py": source}) == []


def test_an_exempt_file_passes(report: Report) -> None:
    files = {"list_signals.py": "from django.dispatch import Signal\n"}
    assert report(no_django_signals, files, "--exempt=list_signals.py", "list_signals.py") == []
