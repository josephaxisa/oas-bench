// Resolve adapter for github.com/getkin/kin-openapi.
//
//	kin-openapi-resolve < {"kind": "resolve", "entry": <path>}
//
// Loads the entry document with external references allowed, as Go tools built on kin-openapi
// do, then bundles it: InternalizeRefs moves what other files define into components and keeps
// internal references, which the judge follows. Prints {"document": ...} or {"error": ...}.
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"strings"

	"github.com/getkin/kin-openapi/openapi3"
)

type request struct {
	Entry string `json:"entry"`
}

func resolve(entry string) (any, error) {
	loader := openapi3.NewLoader()
	loader.IsExternalRefsAllowed = true
	doc, err := loader.LoadFromFile(entry)
	if err != nil {
		return nil, err
	}
	doc.InternalizeRefs(context.Background(), nil)
	return doc, nil
}

func main() {
	var output map[string]any
	var req request
	if err := json.NewDecoder(os.Stdin).Decode(&req); err != nil {
		output = map[string]any{"error": err.Error()}
	} else if req.Entry == "" {
		output = map[string]any{"error": "no entry document"}
	} else if doc, err := resolve(req.Entry); err != nil {
		output = map[string]any{"error": strings.SplitN(err.Error(), "\n", 2)[0]}
	} else {
		output = map[string]any{"document": doc}
	}
	line, err := json.Marshal(output)
	if err != nil {
		line, _ = json.Marshal(map[string]any{"error": fmt.Sprintf("cannot serialize the document: %v", err)})
	}
	fmt.Println(string(line))
}
