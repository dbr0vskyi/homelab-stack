"""Find personal details in what a public repository would publish (personal-details.spec.md).

The check looks for the words of a private list and for four shapes: an email address,
a Tailscale host name, a hardware address and a home folder path. It says where each
one is and never repeats it.

This package imports the standard library only, and itself by relative imports, so that
it starts fast and also runs as a copy outside the project.
"""
