load("//tools:defs.bzl", "pytest_test")
load("@aspect_rules_py//py:defs.bzl", "py_binary")
load("@pypi_moounit//:requirements.bzl", "requirement")

def moounit_test(
        name,
        deps = [],
        data = [],
        args = [],
        extension = None,
        debug = False,
        expectations_file = "expectations.json",
        **kwargs):
    """
    Wrapper around pytest_test that automatically adds moounit dependencies
    and supports record/replay mode.
    """

    test_args = list(args)
    test_data = list(data)

    if debug:
        test_args = test_args + ["-s"]

    if extension:
        test_args = test_args + ["--extension-path='$(locations %s)'" % extension]
        test_data = test_data + [extension]

    resolved_expectations = expectations_file
    file_matches = native.glob([expectations_file], allow_empty = True) if expectations_file else []
    if expectations_file and not file_matches and not expectations_file.endswith(".gz"):
        gz_candidate = expectations_file + ".gz"
        gz_matches = native.glob([gz_candidate], allow_empty = True)
        if gz_matches:
            resolved_expectations = gz_candidate
            file_matches = gz_matches

    if file_matches:
        test_args = test_args + ["--expectations-file=$(location %s)" % resolved_expectations]
        test_data = test_data + [resolved_expectations]

    pytest_test(
        name = name,
        deps = deps + [
            Label("//moounit:moounit"),
        ],
        data = test_data + [
            Label("//moounit:moounit_pyi"),
            Label("//moounit:moounit"),
        ],
        args = test_args,
        **kwargs
    )

    # Generate a runnable record binary target: <name>_record
    srcs = kwargs.get("srcs", [])
    record_args = [
        "--record",
        "-p",
        "moounit.pytest_plugin",
    ]
    if resolved_expectations:
        package_prefix = native.package_name()
        file_path = package_prefix + "/" + resolved_expectations if package_prefix else resolved_expectations
        record_args = record_args + ["--expectations-file=" + file_path]

    if extension:
        record_args = record_args + ["--extension-path='$(locations %s)'" % extension]

    record_args = record_args + ["$(location :%s)" % x for x in srcs]

    py_binary(
        name = name + "_record",
        srcs = [
            Label("//tools:pytest_wrapper.py"),
        ] + srcs,
        main = Label("//tools:pytest_wrapper.py"),
        args = record_args,
        deps = deps + [
            Label("//moounit:moounit"),
            requirement("pytest"),
            requirement("pytest-black"),
            requirement("pytest-pylint"),
        ],
        data = test_data + [
            Label("//moounit:moounit_pyi"),
            Label("//moounit:moounit"),
            Label("//tools:.pylintrc"),
        ],
    )
