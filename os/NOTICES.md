# Notices

Humboldt OS is under the [license of Humboldt](../LICENSE). These parts come from others.

**Letters.** IBM Plex Sans, Serif and Mono, unchanged. Copyright © 2017 IBM Corp. with Reserved Font Name "Plex". [SIL Open Font License 1.1](assets/fonts/OFL.txt).

**Authorities for the web.** `assets/roots` holds the names and keys from the certificates in Mozilla's list of authorities, as Ubuntu's package `ca-certificates` 20261130 has them. Mozilla's list is under the [Mozilla Public License 2.0](https://www.mozilla.org/MPL/2.0/). [`roots.py`](tests/library/roots.py) makes the file again from any set of certificates.

**AES without tables.** `lib/aes.txt` follows the circuit for the S-box by Joan Boyar and René Peralta, [A new combinational logic minimization technique with applications to cryptology](https://eprint.iacr.org/2009/191), and the arrangement of the bits, the rounds and the multiplication for GCM in [BearSSL](https://bearssl.org):

> Copyright (c) 2016 Thomas Pornin <pornin@bolet.org>
>
> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

**The map behind the windows** is calculated, not taken from anywhere. Alexander von Humboldt climbed Chimborazo in 1802, though not to the top. The mountain has 6,263 meters. The land around it is invented.
