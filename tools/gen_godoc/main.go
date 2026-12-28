package main

import (
	"bytes"
	"flag"
	"fmt"
	"go/ast"
	"go/doc"
	"go/parser"
	"go/printer"
	"go/token"
	"html/template"
	"os"
	"path/filepath"
	"strings"
)

const docTemplate = `<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{.PackageName}} - Moosync Go SDK Documentation</title>
    <script>
        (function () {
            try {
                var saved = localStorage.getItem("starlight-theme");
                document.documentElement.dataset.theme = saved === "light" ? "light" : "dark";
            } catch (_err) {
                document.documentElement.dataset.theme = "dark";
            }
        })();
    </script>
    <style>
        :root:not([data-theme="light"]) {
            --bg-color: #212121;
            --text-color: #e5e5e5;
            --heading-color: #ffffff;
            --muted-color: #9a9a9a;
            --code-bg: #151515;
            --border-color: #333333;
            --link-color: #65cb88;
            --link-hover: #b8f0ca;
            --sidebar-bg: #151515;
            --surface-bg: #282828;
            --active-bg: #162b1f;
            --accent: #65cb88;
            color-scheme: dark;
        }
        :root[data-theme="light"] {
            --bg-color: #ffffff;
            --text-color: #0f172a;
            --heading-color: #0f172a;
            --muted-color: #475569;
            --code-bg: #f8fafc;
            --border-color: #e2e8f0;
            --link-color: #1f8a4c;
            --link-hover: #0f4c29;
            --sidebar-bg: #f8fafc;
            --surface-bg: #f1f5f9;
            --active-bg: #d6f5e0;
            --accent: #1f8a4c;
            color-scheme: light;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            line-height: 1.6;
            color: var(--text-color);
            background: var(--bg-color);
            margin: 0;
            padding: 0;
            display: flex;
        }
        #sidebar {
            width: 280px;
            background: var(--sidebar-bg);
            border-right: 1px solid var(--border-color);
            padding: 24px;
            height: 100vh;
            position: sticky;
            top: 0;
            overflow-y: auto;
            box-sizing: border-box;
            scrollbar-width: thin;
            scrollbar-color: var(--border-color) transparent;
        }
        #sidebar::-webkit-scrollbar { width: 6px; }
        #sidebar::-webkit-scrollbar-thumb {
            background: var(--border-color);
            border-radius: 3px;
        }
        #sidebar code {
            display: inline-block;
            max-width: 100%;
            overflow-wrap: anywhere;
            white-space: normal;
            word-break: break-word;
            box-sizing: border-box;
        }
        #content {
            flex: 1;
            padding: 40px 60px;
            max-width: 960px;
        }
        h1, h2, h3, h4 {
            color: var(--heading-color);
            border-bottom: 1px solid var(--border-color);
            padding-bottom: 8px;
        }
        h1 { font-size: 2rem; }
        h2 { font-size: 1.5rem; margin-top: 32px; }
        h3 { font-size: 1.2rem; margin-top: 24px; border-bottom: none; }
        h4 { font-size: 1rem; margin-top: 16px; border-bottom: none; color: var(--muted-color); }
        a { color: var(--link-color); text-decoration: none; }
        a:hover { color: var(--link-hover); text-decoration: underline; }
        pre, code {
            font-family: ui-monospace, "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace;
            background: var(--code-bg);
        }
        pre {
            padding: 16px;
            overflow-x: auto;
            border: 1px solid var(--border-color);
            border-radius: 10px;
        }
        code {
            padding: 2px 6px;
            font-size: 0.9em;
            border-radius: 5px;
            border: 1px solid var(--border-color);
        }
        pre code {
            padding: 0;
            background: none;
            border: none;
        }
        .doc { margin-bottom: 20px; white-space: pre-wrap; color: var(--text-color); }
        .item { margin-bottom: 30px; }
        .back-nav {
            margin-bottom: 20px;
            font-size: 0.9rem;
        }
        .back-nav a {
            display: inline-block;
            padding: 0.4rem 0.7rem;
            border-radius: 8px;
            border: 1px solid var(--border-color);
            background: var(--surface-bg);
            font-weight: 600;
            text-decoration: none;
            white-space: nowrap;
        }
        .back-nav a:hover {
            border-color: var(--accent);
            text-decoration: none;
        }
        .pkg-nav {
            list-style: none;
            padding-left: 0;
        }
        .pkg-nav li {
            margin-bottom: 4px;
        }
        .pkg-nav a {
            display: block;
            padding: 4px 10px;
            border-radius: 6px;
            color: var(--text-color);
        }
        .pkg-nav a:hover {
            background: var(--surface-bg);
            color: var(--link-color);
            text-decoration: none;
        }
        .pkg-nav a.active {
            font-weight: 600;
            color: var(--accent);
            background: var(--active-bg);
            border: 1px solid rgba(101, 203, 136, 0.35);
        }
    </style>
</head>
<body>
    <div id="sidebar">
        <div class="back-nav">
            <a href="../index.html">&larr; Back to Docs</a>
        </div>
        <h3>Package {{.PackageName}}</h3>
        <p><strong>Import:</strong><br><code>{{.ImportPath}}</code></p>
        {{if .AllPackages}}
        <h4>Packages</h4>
        <ul class="pkg-nav">
            {{range .AllPackages}}
            <li><a href="{{.File}}"{{if eq .File $.CurrentFile}} class="active"{{end}}>{{.Label}}</a></li>
            {{end}}
        </ul>
        {{end}}
        <h4>Index</h4>
        <ul>
            <li><a href="#overview">Overview</a></li>
            {{if .Constants}}<li><a href="#constants">Constants</a></li>{{end}}
            {{if .Variables}}<li><a href="#variables">Variables</a></li>{{end}}
            {{if .Functions}}<li><a href="#functions">Functions</a></li>{{end}}
            {{if .Types}}
            <li><a href="#types">Types</a>
                <ul>
                {{range .Types}}
                    <li><a href="#type-{{.Name}}">{{.Name}}</a></li>
                {{end}}
                </ul>
            </li>
            {{end}}
        </ul>
    </div>
    <div id="content">
        <h1 id="overview">package {{.PackageName}}</h1>
        <p><code>import "{{.ImportPath}}"</code></p>
        <div class="doc">{{.Doc}}</div>

        {{if .Constants}}
        <h2 id="constants">Constants</h2>
        {{range .Constants}}
        <pre><code>{{.Decl}}</code></pre>
        <div class="doc">{{.Doc}}</div>
        {{end}}
        {{end}}

        {{if .Variables}}
        <h2 id="variables">Variables</h2>
        {{range .Variables}}
        <pre><code>{{.Decl}}</code></pre>
        <div class="doc">{{.Doc}}</div>
        {{end}}
        {{end}}

        {{if .Functions}}
        <h2 id="functions">Functions</h2>
        {{range .Functions}}
        <div class="item" id="func-{{.Name}}">
            <h3>func <a href="#func-{{.Name}}">{{.Name}}</a></h3>
            <pre><code>{{.Decl}}</code></pre>
            <div class="doc">{{.Doc}}</div>
        </div>
        {{end}}
        {{end}}

        {{if .Types}}
        <h2 id="types">Types</h2>
        {{range .Types}}
        {{$typeName := .Name}}
        <div class="item" id="type-{{.Name}}">
            <h3>type <a href="#type-{{.Name}}">{{.Name}}</a></h3>
            <pre><code>{{.Decl}}</code></pre>
            <div class="doc">{{.Doc}}</div>

            {{range .Funcs}}
            <div id="func-{{.Name}}" style="margin-left: 20px;">
                <h4>func <a href="#func-{{.Name}}">{{.Name}}</a></h4>
                <pre><code>{{.Decl}}</code></pre>
                <div class="doc">{{.Doc}}</div>
            </div>
            {{end}}

            {{range .Methods}}
            <div id="method-{{$typeName}}.{{.Name}}" style="margin-left: 20px;">
                <h4>func ({{.Recv}}) <a href="#method-{{$typeName}}.{{.Name}}">{{.Name}}</a></h4>
                <pre><code>{{.Decl}}</code></pre>
                <div class="doc">{{.Doc}}</div>
            </div>
            {{end}}
        </div>
        {{end}}
        {{end}}
    </div>
</body>
</html>
`

type FuncDoc struct {
	Name string
	Decl string
	Doc  string
	Recv string
}

type TypeDoc struct {
	Name    string
	Decl    string
	Doc     string
	Funcs   []FuncDoc
	Methods []FuncDoc
}

type ConstVarDoc struct {
	Decl string
	Doc  string
}

type PackageLink struct {
	Label string
	File  string
}

type TemplateData struct {
	PackageName string
	ImportPath  string
	Doc         string
	CurrentFile string
	AllPackages []PackageLink
	Constants   []ConstVarDoc
	Variables   []ConstVarDoc
	Functions   []FuncDoc
	Types       []TypeDoc
}

type extraPkgFlag []string

func (e *extraPkgFlag) String() string {
	return strings.Join(*e, ",")
}

func (e *extraPkgFlag) Set(value string) error {
	*e = append(*e, value)
	return nil
}

type pkgSpec struct {
	outFile    string
	label      string
	importPath string
	sourcePath string
}

func nodeToString(fset *token.FileSet, node ast.Node) string {
	var buf bytes.Buffer
	if err := printer.Fprint(&buf, fset, node); err != nil {
		return ""
	}
	return buf.String()
}

func parsePackage(sourcePath string, importPath string) (*token.FileSet, *doc.Package, string, error) {
	fset := token.NewFileSet()
	info, err := os.Stat(sourcePath)
	if err != nil {
		return nil, nil, "", err
	}

	if !info.IsDir() {
		file, err := parser.ParseFile(fset, sourcePath, nil, parser.ParseComments)
		if err != nil {
			return nil, nil, "", err
		}
		pkg := &ast.Package{
			Name:  file.Name.Name,
			Files: map[string]*ast.File{sourcePath: file},
		}
		return fset, doc.New(pkg, importPath, doc.AllDecls|doc.PreserveAST), file.Name.Name, nil
	}

	pkgs, err := parser.ParseDir(fset, sourcePath, func(fi os.FileInfo) bool {
		return !strings.HasSuffix(fi.Name(), "_test.go")
	}, parser.ParseComments)
	if err != nil {
		return nil, nil, "", err
	}

	for name, astPkg := range pkgs {
		if strings.HasSuffix(name, "_test") {
			continue
		}
		return fset, doc.New(astPkg, importPath, doc.AllDecls|doc.PreserveAST), name, nil
	}
	return nil, nil, "", fmt.Errorf("no package found in %s", sourcePath)
}

func renderPackage(tmpl *template.Template, spec pkgSpec, outDir string, nav []PackageLink) error {
	fset, targetPkg, pkgName, err := parsePackage(spec.sourcePath, spec.importPath)
	if err != nil {
		return fmt.Errorf("error parsing %s: %w", spec.sourcePath, err)
	}

	data := TemplateData{
		PackageName: pkgName,
		ImportPath:  spec.importPath,
		Doc:         strings.TrimSpace(targetPkg.Doc),
		CurrentFile: spec.outFile,
		AllPackages: nav,
	}

	for _, f := range targetPkg.Funcs {
		data.Functions = append(data.Functions, FuncDoc{
			Name: f.Name,
			Decl: nodeToString(fset, f.Decl),
			Doc:  strings.TrimSpace(f.Doc),
		})
	}

	for _, t := range targetPkg.Types {
		tDoc := TypeDoc{
			Name: t.Name,
			Decl: nodeToString(fset, t.Decl),
			Doc:  strings.TrimSpace(t.Doc),
		}
		for _, f := range t.Funcs {
			tDoc.Funcs = append(tDoc.Funcs, FuncDoc{
				Name: f.Name,
				Decl: nodeToString(fset, f.Decl),
				Doc:  strings.TrimSpace(f.Doc),
			})
		}
		for _, m := range t.Methods {
			tDoc.Methods = append(tDoc.Methods, FuncDoc{
				Name: m.Name,
				Decl: nodeToString(fset, m.Decl),
				Doc:  strings.TrimSpace(m.Doc),
				Recv: m.Recv,
			})
		}
		data.Types = append(data.Types, tDoc)
	}

	for _, c := range targetPkg.Consts {
		data.Constants = append(data.Constants, ConstVarDoc{
			Decl: nodeToString(fset, c.Decl),
			Doc:  strings.TrimSpace(c.Doc),
		})
	}

	for _, v := range targetPkg.Vars {
		data.Variables = append(data.Variables, ConstVarDoc{
			Decl: nodeToString(fset, v.Decl),
			Doc:  strings.TrimSpace(v.Doc),
		})
	}

	outFile, err := os.Create(filepath.Join(outDir, spec.outFile))
	if err != nil {
		return fmt.Errorf("error creating %s: %w", spec.outFile, err)
	}
	defer outFile.Close()

	if err := tmpl.Execute(outFile, data); err != nil {
		return fmt.Errorf("error rendering %s: %w", spec.outFile, err)
	}
	return nil
}

func main() {
	srcDir := flag.String("src_dir", "", "Directory containing primary Go source files")
	outDir := flag.String("out_dir", "", "Output directory for HTML documentation")
	importPath := flag.String("import_path", "github.com/Moosync/extensions-sdk/wasm-extension-go/pkg/api", "Go import path")
	var extraPkgs extraPkgFlag
	flag.Var(&extraPkgs, "extra_pkg", "Extra package spec: <out_name>=<import_path>=<dir_or_file>")
	flag.Parse()

	if *srcDir == "" || *outDir == "" {
		fmt.Fprintf(os.Stderr, "Usage: gen_godoc -src_dir <dir> -out_dir <dir> [-extra_pkg name=import=path]\n")
		os.Exit(1)
	}

	specs := []pkgSpec{
		{
			outFile:    "index.html",
			label:      "pkg/api",
			importPath: *importPath,
			sourcePath: *srcDir,
		},
	}

	for _, raw := range extraPkgs {
		parts := strings.SplitN(raw, "=", 3)
		if len(parts) != 3 {
			fmt.Fprintf(os.Stderr, "Invalid -extra_pkg %q: expected name=import_path=dir_or_file\n", raw)
			os.Exit(1)
		}
		name, imp, src := parts[0], parts[1], parts[2]
		specs = append(specs, pkgSpec{
			outFile:    name + ".html",
			label:      name,
			importPath: imp,
			sourcePath: src,
		})
	}

	nav := make([]PackageLink, 0, len(specs))
	for _, spec := range specs {
		nav = append(nav, PackageLink{
			Label: spec.label,
			File:  spec.outFile,
		})
	}

	if err := os.MkdirAll(*outDir, 0755); err != nil {
		fmt.Fprintf(os.Stderr, "Error creating output dir: %v\n", err)
		os.Exit(1)
	}

	tmpl, err := template.New("doc").Parse(docTemplate)
	if err != nil {
		fmt.Fprintf(os.Stderr, "Error parsing template: %v\n", err)
		os.Exit(1)
	}

	for _, spec := range specs {
		if err := renderPackage(tmpl, spec, *outDir, nav); err != nil {
			fmt.Fprintf(os.Stderr, "%v\n", err)
			os.Exit(1)
		}
	}

	fmt.Printf("Generated Go documentation (%d packages) in %s\n", len(specs), *outDir)
}
