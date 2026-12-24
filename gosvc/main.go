package main

import (
	"fmt"

	"github.com/google/uuid"
	"github.com/pkg/errors"
)

// newID returns a new random identifier.
func newID() string {
	return uuid.NewString()
}

// mustParse checks that text is a valid identifier.
func mustParse(text string) (uuid.UUID, error) {
	id, err := uuid.Parse(text)
	if err != nil {
		return uuid.Nil, errors.Wrap(err, "parse id")
	}
	return id, nil
}

func main() {
	id, err := mustParse(newID())
	if err != nil {
		panic(err)
	}
	fmt.Println(id)
}
