# repo_descriptions.json

Evidence file: repository description, archived banner, license SPDX and capture timestamp per GitHub repository,
read from the repository page and stored with `captured_at` and `source`.

It exists so classification is based on a recorded observation rather than on a guess, and so a reviewer can see
what the classifier actually saw. GitHub's boilerplate line ("Contribute to … development by creating an
account") is stripped before use and never treated as a description.
