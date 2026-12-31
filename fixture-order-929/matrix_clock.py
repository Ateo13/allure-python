"""Control only Allure's two time sources. Record pytest events independently of JSON."""

import json
import os
from pathlib import Path
from unittest.mock import patch

import allure
import allure_commons
import pytest
from allure_commons import reporter
from allure_pytest import listener

specs = json.loads(Path("ten/cases.json").read_text())

tick = 1700000000000
events = {}
current = None
calls = {}
time_log = {}


def now():
    return tick


def pytest_configure(config):
    for lib in (listener, reporter):
        clock = patch.object(lib, "now", now)
        clock.start()
        config.add_cleanup(clock.stop)
    allure_commons.plugin_manager.register(auditor)
    config.add_cleanup(lambda: allure_commons.plugin_manager.unregister(auditor))


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item):
    global current, tick
    current = item.name.removeprefix("test_")
    tick += 2
    events[current] = {
        "before": [],
        "after": [],
        "actual_before": [],
        "actual_after": [],
        "post": [],
    }


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_fixture_setup(fixturedef, request):
    global tick
    key = current
    name = fixturedef.argname
    calls[fixturedef] = (key, name)
    pos = len(events[key]["before"])
    if pos and specs[key]["mask"] & (1 << (pos - 1)):
        tick += 1 + (pos + int(key[1:])) % 4
    events[key]["before"].append([name, fixturedef.scope, tick])
    result = yield
    return result


def pytest_fixture_post_finalizer(fixturedef):
    if fixturedef in calls:
        key, name = calls.pop(fixturedef)
        events[key]["post"].append(name)


class Trace:
    @allure_commons.hookimpl(tryfirst=True, hookwrapper=True)
    def start_fixture(self, parent_uuid, uuid, name):
        global tick
        key = time_log[parent_uuid]
        pos = len(events[key]["after"])
        if pos and specs[key]["mask"] & (1 << (9 - pos)):
            tick += 1 + pos % 3
        events[key]["after"].append([name, tick])
        yield


auditor = Trace()


def stage(key, name, phase):
    global tick
    events[key]["actual_" + phase].append(name)
    pos = len(events[key][phase]) - 1
    mask = specs[key]["mask"]
    with allure.step(phase + " " + name):
        if phase == "before":
            if mask & (1 << pos):
                tick += 1 + pos % 3
        elif pos < 9 and mask & (1 << (8 - pos)):
            tick += 1 + pos % 2


def pytest_sessionstart(session):
    def wrap(method, func):
        old = getattr(reporter.AllureReporter, method)

        def run(self, uuid, *args, **kwargs):
            item = self.get_item(uuid)
            result = old(self, uuid, *args, **kwargs)
            func(item)
            return result

        setattr(reporter.AllureReporter, method, run)
        session.config.add_cleanup(
            lambda: setattr(reporter.AllureReporter, method, old)
        )

    old = reporter.AllureReporter.start_group

    def start_group(self, uuid, group):
        time_log[uuid] = current
        return old(self, uuid, group)

    reporter.AllureReporter.start_group = start_group
    session.config.add_cleanup(
        lambda: setattr(reporter.AllureReporter, "start_group", old)
    )

    def record(phase):
        def capture(item):
            key = current if phase == "before" else time_log.pop(id(item))
            events[key].setdefault("raw_" + phase, []).append(
                [
                    item.name,
                    item.start,
                    item.stop,
                    [[s.name, s.start, s.stop] for s in item.steps],
                ]
            )

        return capture

    old_after = reporter.AllureReporter.start_after_fixture

    def after(self, parent_uuid, uuid, fixture):
        time_log[id(fixture)] = time_log[parent_uuid]
        return old_after(self, parent_uuid, uuid, fixture)

    reporter.AllureReporter.start_after_fixture = after
    session.config.add_cleanup(
        lambda: setattr(reporter.AllureReporter, "start_after_fixture", old_after)
    )
    wrap("stop_before_fixture", record("before"))
    wrap("stop_after_fixture", record("after"))


def pytest_sessionfinish(session, exitstatus):
    path = Path(
        os.environ["AUDIT"] + "." + os.environ.get("PYTEST_XDIST_WORKER", "main")
    )
    path.write_text(json.dumps(events))
