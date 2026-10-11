// Resolve adapter for JavaScript OpenAPI libraries.
//
//   node resolve.mjs <directory holding node_modules> <library>
//
// Reads {"kind": "resolve", "entry": <path>} on stdin and prints {"document": ...} or {"error": ...}.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { pathToFileURL } from "node:url";

const [prefix, library] = process.argv.slice(2);
const load = async (name) => import(pathToFileURL(createRequire(path.join(prefix, "package.json")).resolve(name)));

// Circular references are kept as $ref so the result serializes; the judge follows internal references.
const dereference = async (name, entry) => {
  const module = await load(name);
  const parser = module.dereference ? module : module.default;
  return parser.dereference(entry, { dereference: { circular: "ignore" } });
};

const resolvers = {
  "@apidevtools/swagger-parser": (entry) => dereference("@apidevtools/swagger-parser", entry),
  "@readme/openapi-parser": (entry) => dereference("@readme/openapi-parser", entry),
  // Redocly bundles: other files are inlined and internal references are kept.
  "@redocly/openapi-core": async (entry) => {
    const { bundle, createConfig } = await load("@redocly/openapi-core");
    const result = await bundle({ ref: entry, config: await createConfig({}) });
    return result.bundle.parsed;
  },
};

let output;
try {
  const { entry } = JSON.parse(readFileSync(0, "utf8"));
  output = { document: await resolvers[library](entry) };
} catch (error) {
  output = { error: String(error?.message ?? error).split("\n")[0] };
}
process.stdout.write(JSON.stringify(output) + "\n");
