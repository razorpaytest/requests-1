package main

import (
	"fmt"

	"github.com/google/uuid"
)

// newID returns a new random identifier.
func newID() string {
	return uuid.NewString()
}

func main() {
	fmt.Println(newID())
}
