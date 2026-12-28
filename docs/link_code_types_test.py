"""Unit tests for docs/link_code_types.py."""

import pathlib
import tempfile
import unittest

from docs import link_code_types


class LinkCodeTypesTest(unittest.TestCase):
    def _build_fixture_site(self, root: pathlib.Path) -> None:
        (root / "rust/moosync_edk/types").mkdir(parents=True)
        (root / "rust/moosync_edk/types/struct.CustomRequest.html").write_text("")
        (root / "rust/moosync_edk/types/struct.CustomRequestResponse.html").write_text("")
        (root / "rust/moosync_edk/types/type.MoosyncResult.html").write_text("")
        (root / "rust/moosync_edk/websocket").mkdir(parents=True)
        (root / "rust/moosync_edk/websocket/struct.WebSocketClient.html").write_text("")
        (root / "rust/moosync_edk/process").mkdir(parents=True)
        (root / "rust/moosync_edk/process/struct.ChildProcess.html").write_text("")

        (root / "go").mkdir(parents=True)
        (root / "go/index.html").write_text(
            '<h3 id="type-WebSocketClient">type WebSocketClient</h3>'
            '<h3 id="type-ChildProcess">type ChildProcess</h3>'
        )

        (root / "py/moosync_edk").mkdir(parents=True)
        (root / "py/moosync_edk.html").write_text('<section id="WebSocketClient"></section>')
        (root / "py/moosync_edk/websocket.html").write_text(
            '<section id="WebSocketClient"></section>'
        )
        (root / "py/moosync_edk/process.html").write_text(
            '<section id="ChildProcess"></section>'
        )

        (root / "js/classes").mkdir(parents=True)
        (root / "js/classes/WebSocketClient.html").write_text("")
        (root / "js/classes/Error.html").write_text("")

    def test_collect_all_symbols(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._build_fixture_site(root)

            symbols = link_code_types.collect_all_symbols(root)

            self.assertEqual(
                symbols["rust"]["CustomRequest"],
                "rust/moosync_edk/types/struct.CustomRequest.html",
            )
            self.assertEqual(
                symbols["rust"]["WebSocketClient"],
                "rust/moosync_edk/websocket/struct.WebSocketClient.html",
            )
            self.assertEqual(
                symbols["go"]["WebSocketClient"],
                "go/index.html#type-WebSocketClient",
            )
            self.assertEqual(
                symbols["python"]["WebSocketClient"],
                "py/moosync_edk/websocket.html#WebSocketClient",
            )
            self.assertEqual(
                symbols["ts"]["WebSocketClient"],
                "js/classes/WebSocketClient.html",
            )
            self.assertNotIn("Error", symbols["ts"])

    def test_links_rust_types_and_preserves_spans_and_entities(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._build_fixture_site(root)
            symbols = link_code_types.collect_all_symbols(root)

            html = (
                '<pre data-language="rust">'
                '<span style="--0:#D6DEEB;--1:#403F53"> CustomRequest) </span>'
                '<span style="--0:#7FDBCA;--1:#096E72">-&gt;</span>'
                '<span style="--0:#D6DEEB;--1:#403F53"> MoosyncResult&#x3C;CustomRequestResponse&gt;</span>'
                '<span style="--0:#637777;font-style:italic">// CustomRequest comment</span>'
                '<span style="--0:#ECC48D">"CustomRequest"</span>'
                "</pre>"
            )

            updated, count = link_code_types.link_html_content(html, symbols, "../../")

            self.assertEqual(count, 3)
            self.assertIn(
                '<span style="--0:#D6DEEB;--1:#403F53"> <a class="ec-type-link" href="../../rust/moosync_edk/types/struct.CustomRequest.html">CustomRequest</a>) </span>',
                updated,
            )
            self.assertIn(
                '<a class="ec-type-link" href="../../rust/moosync_edk/types/type.MoosyncResult.html">MoosyncResult</a>&#x3C;<a class="ec-type-link" href="../../rust/moosync_edk/types/struct.CustomRequestResponse.html">CustomRequestResponse</a>&gt;',
                updated,
            )
            self.assertIn("// CustomRequest comment</span>", updated)
            self.assertIn('"CustomRequest"</span>', updated)

    def test_skips_non_sdk_languages_and_processes_site_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._build_fixture_site(root)
            page = root / "tutorials/net/index.html"
            page.parent.mkdir(parents=True)
            page.write_text(
                '<pre data-language="starlark"><span style="--0:#D6DEEB">WebSocketClient</span></pre>'
                '<pre data-language="ts"><span style="--0:#D6DEEB">WebSocketClient Error</span></pre>'
            )

            count = link_code_types.process_site(root)
            result = page.read_text()

            self.assertEqual(count, 1)
            self.assertIn(
                '<pre data-language="starlark"><span style="--0:#D6DEEB">WebSocketClient</span></pre>',
                result,
            )
            self.assertIn(
                '<a class="ec-type-link" href="../../js/classes/WebSocketClient.html">WebSocketClient</a> Error',
                result,
            )


if __name__ == "__main__":
    unittest.main()
