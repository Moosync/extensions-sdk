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
        (root / "rust/moosync_edk/api").mkdir(parents=True)
        (root / "rust/moosync_edk/api/index.html").write_text("")
        (root / "rust/moosync_edk/api/trait.Provider.html").write_text(
            '<h3 id="method.requested_search_result">requested_search_result</h3>'
        )
        (root / "rust/moosync_edk/websocket").mkdir(parents=True)
        (root / "rust/moosync_edk/websocket/index.html").write_text("")
        (root / "rust/moosync_edk/websocket/struct.WebSocketClient.html").write_text(
            '<h3 id="method.on_message">on_message</h3>'
        )
        (root / "rust/moosync_edk/http").mkdir(parents=True)
        (root / "rust/moosync_edk/http/fn.batch_get.html").write_text("")
        (root / "rust/moosync_edk/index.html").write_text("")

        (root / "go").mkdir(parents=True)
        (root / "go/index.html").write_text(
            '<div id="func-SpawnProcess"></div>'
            '<div id="type-Provider"><pre><code>type Provider interface {\n'
            '\tRequestedSearchResult(req *extensions.RequestedSearchResultRequest) error\n'
            '}</code></pre></div>'
            '<h3 id="type-WebSocketClient">type WebSocketClient</h3>'
            '<div id="func-ConnectWebSocket"></div>'
            '<div id="method-WebSocketClient.OnMessage"></div>'
        )
        (root / "go/extensions.html").write_text(
            '<h3 id="type-CustomRequest">type CustomRequest</h3>'
        )

        (root / "py/moosync_edk").mkdir(parents=True)
        (root / "py/moosync_edk.html").write_text(
            '<section id="WebSocketClient"></section>'
        )
        (root / "py/moosync_edk/websocket.html").write_text(
            '<section id="WebSocketClient"></section>'
            '<div id="WebSocketClient.on_message"></div>'
        )
        (root / "py/moosync_edk/http.html").write_text(
            '<div id="http_get"></div>'
        )
        (root / "py/moosync_edk/generated_api.html").write_text(
            '<div id="Extension"></div>'
            '<div id="Extension.requested_search_result"></div>'
            '<div id="ExtensionApi.set_account"></div>'
        )
        (root / "py/core/types/protos").mkdir(parents=True)
        (root / "py/core/types/protos/extensions_pb2.html").write_text(
            '<section id="CustomRequest"></section>'
        )

        (root / "js/classes").mkdir(parents=True)
        (root / "js/classes/WebSocketClient.html").write_text(
            '<section id="onMessage"></section>'
        )
        (root / "js/classes/Error.html").write_text("")
        (root / "js/functions").mkdir(parents=True)
        (root / "js/functions/getApi.html").write_text("")
        (root / "js/functions/handle_extension_command.html").write_text("")
        (root / "js/interfaces").mkdir(parents=True)
        (root / "js/interfaces/ExtensionEventMap.html").write_text(
            '<section id="requestedSearchResult"></section>'
            '<section id="performAccountLogin"></section>'
        )
        (root / "js/index.html").write_text("")

    def test_collect_all_symbols(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._build_fixture_site(root)

            symbols = link_code_types.collect_all_symbols(root)

            self.assertEqual(
                symbols["rust"]["identifiers"]["CustomRequest"],
                "rust/moosync_edk/types/struct.CustomRequest.html",
            )
            self.assertEqual(
                symbols["rust"]["identifiers"]["batch_get"],
                "rust/moosync_edk/http/fn.batch_get.html",
            )
            self.assertEqual(
                symbols["rust"]["identifiers"]["requested_search_result"],
                "rust/moosync_edk/api/trait.Provider.html#method.requested_search_result",
            )
            self.assertEqual(
                symbols["rust"]["imports"]["moosync_edk"],
                "rust/moosync_edk/index.html",
            )

            self.assertEqual(
                symbols["go"]["identifiers"]["CustomRequest"],
                "go/extensions.html#type-CustomRequest",
            )
            self.assertEqual(
                symbols["go"]["identifiers"]["OnMessage"],
                "go/index.html#method-WebSocketClient.OnMessage",
            )
            self.assertEqual(
                symbols["go"]["identifiers"]["RequestedSearchResult"],
                "go/index.html#type-Provider",
            )
            self.assertEqual(
                symbols["go"]["strings"]["github.com/moosync/moosync/types/extensions"],
                "go/extensions.html",
            )

            self.assertEqual(
                symbols["python"]["identifiers"]["http_get"],
                "py/moosync_edk/http.html#http_get",
            )
            self.assertEqual(
                symbols["python"]["identifiers"]["requested_search_result"],
                "py/moosync_edk/generated_api.html#Extension.requested_search_result",
            )
            self.assertEqual(
                symbols["python"]["imports"]["extensions_pb2"],
                "py/core/types/protos/extensions_pb2.html",
            )

            self.assertEqual(
                symbols["ts"]["identifiers"]["getApi"],
                "js/functions/getApi.html",
            )
            self.assertEqual(
                symbols["ts"]["identifiers"]["onMessage"],
                "js/classes/WebSocketClient.html#onMessage",
            )
            self.assertEqual(
                symbols["ts"]["strings"]["requestedSearchResult"],
                "js/interfaces/ExtensionEventMap.html#requestedSearchResult",
            )
            self.assertEqual(
                symbols["ts"]["strings"]["wasm-extension-js"],
                "js/index.html",
            )
            self.assertNotIn("Error", symbols["ts"]["identifiers"])

    def test_links_rust_imports_types_and_methods(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._build_fixture_site(root)
            symbols = link_code_types.collect_all_symbols(root)

            html = (
                '<pre data-language="rust">'
                '<div class="ec-line"><div class="code">'
                '<span style="--0:#C792EA">use</span>'
                '<span style="--0:#D6DEEB"> moosync_edk::websocket::WebSocketClient;</span>'
                "</div></div>"
                '<div class="ec-line"><div class="code">'
                '<span style="--0:#D6DEEB"> CustomRequest) </span>'
                '<span style="--0:#D6DEEB"> MoosyncResult&#x3C;CustomRequestResponse&gt;</span>'
                '<span style="--0:#637777;font-style:italic">// CustomRequest comment</span>'
                "</div></div>"
                "</pre>"
            )

            updated, count = link_code_types.link_html_content(html, symbols, "../../")

            self.assertEqual(count, 6)
            self.assertIn(
                'href="../../rust/moosync_edk/index.html">moosync_edk</a>',
                updated,
            )
            self.assertIn(
                'href="../../rust/moosync_edk/websocket/index.html">websocket</a>',
                updated,
            )
            self.assertIn(
                'href="../../rust/moosync_edk/types/struct.CustomRequest.html">CustomRequest</a>',
                updated,
            )
            self.assertIn("// CustomRequest comment</span>", updated)

    def test_links_go_imports_protos_and_methods(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._build_fixture_site(root)
            symbols = link_code_types.collect_all_symbols(root)

            html = (
                '<pre data-language="go">'
                '<div class="ec-line"><div class="code">'
                '<span style="--0:#ECC48D">"github.com/moosync/moosync/types/extensions"</span>'
                "</div></div>"
                '<div class="ec-line"><div class="code">'
                '<span style="--0:#D6DEEB">extensions.CustomRequest api.ConnectWebSocket client.OnMessage</span>'
                "</div></div>"
                "</pre>"
            )

            updated, count = link_code_types.link_html_content(html, symbols, "../../")

            self.assertEqual(count, 4)
            self.assertIn('href="../../go/extensions.html">github.com/moosync/moosync/types/extensions</a>', updated)
            self.assertIn('href="../../go/extensions.html#type-CustomRequest">CustomRequest</a>', updated)
            self.assertIn('href="../../go/index.html#func-ConnectWebSocket">ConnectWebSocket</a>', updated)
            self.assertIn('href="../../go/index.html#method-WebSocketClient.OnMessage">OnMessage</a>', updated)

    def test_links_python_imports_functions_and_methods(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._build_fixture_site(root)
            symbols = link_code_types.collect_all_symbols(root)

            html = (
                '<pre data-language="python">'
                '<div class="ec-line"><div class="code">'
                '<span style="--0:#C792EA">from</span>'
                '<span style="--0:#D6DEEB"> core.types.protos </span>'
                '<span style="--0:#C792EA">import</span>'
                '<span style="--0:#D6DEEB"> extensions_pb2</span>'
                "</div></div>"
                '<div class="ec-line"><div class="code">'
                '<span style="--0:#D6DEEB">def requested_search_result(self, req): http_get(url); self.api.set_account(x)</span>'
                "</div></div>"
                "</pre>"
            )

            updated, count = link_code_types.link_html_content(html, symbols, "../../")

            self.assertEqual(count, 4)
            self.assertIn('href="../../py/core/types/protos/extensions_pb2.html">extensions_pb2</a>', updated)
            self.assertIn('href="../../py/moosync_edk/generated_api.html#Extension.requested_search_result">requested_search_result</a>', updated)
            self.assertIn('href="../../py/moosync_edk/http.html#http_get">http_get</a>', updated)
            self.assertIn('href="../../py/moosync_edk/generated_api.html#ExtensionApi.set_account">set_account</a>', updated)

    def test_links_ts_imports_events_functions_and_methods(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._build_fixture_site(root)
            symbols = link_code_types.collect_all_symbols(root)

            html = (
                '<pre data-language="ts">'
                '<div class="ec-line"><div class="code">'
                '<span style="--0:#D6DEEB">import { getApi } from </span>'
                '<span style="--0:#ECC48D">"wasm-extension-js"</span>'
                "</div></div>"
                '<div class="ec-line"><div class="code">'
                '<span style="--0:#D6DEEB">api.on(</span>'
                '<span style="--0:#ECC48D">"requestedSearchResult"</span>'
                '<span style="--0:#D6DEEB">, cb); client.onMessage(fn);</span>'
                "</div></div>"
                "</pre>"
            )

            updated, count = link_code_types.link_html_content(html, symbols, "../../")

            self.assertEqual(count, 4)
            self.assertIn('href="../../js/functions/getApi.html">getApi</a>', updated)
            self.assertIn('href="../../js/index.html">wasm-extension-js</a>', updated)
            self.assertIn('href="../../js/interfaces/ExtensionEventMap.html#requestedSearchResult">requestedSearchResult</a>', updated)
            self.assertIn('href="../../js/classes/WebSocketClient.html#onMessage">onMessage</a>', updated)


if __name__ == "__main__":
    unittest.main()
