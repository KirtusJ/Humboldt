# Tasks

Each program is a text file, for example `W1.hn`. The input is the first parameter of main.

*Note.* The models had [PAGE.txt](PAGE.txt), the page of version 0.2. The hidden inputs in [tasks.py](tasks.py) are a second edition. Those of W2 and D2 no longer depend on Python's hash seed, and W3 has an empty input. [INPUTS.txt](INPUTS.txt) holds the SHA-256 of each task's inputs.

## W1

Write a program that works out a sum. The input has whole numbers from 0 to 9999, the signs + - *, parentheses and spaces. * comes before + and -, and signs of equal rank go from left to right. A sign always stands between two values. The input is always valid and nests at most 10 deep. No value on the way needs more than 32 bits. Answer with the result as an integer.

- `b'1+2*3'` gives `7`
- `b'(8 - 3) * (2+ 1)'` gives `15`
- `b'7'` gives `7`
- `b'10-4-3'` gives `3`
- `b'2*(3+(4-1)*5)-6'` gives `30`

## W2

Write a program that looks something up. The first input line is a name. After the line break comes one JSON object on one line. Its values are all strings. Names in it are different from each other and contain only letters. A value may contain any characters, among them { } : , and the escapes \" \\ and \n. There can be spaces between the parts, but not inside names. Write out the value that belongs to the name, with its escapes turned into the characters they stand for. If the name is not in the object, write out a single ?.

- `b'b\n{"a":"one","b":"two"}'` gives `b'two'`
- `b'key\n{ "k" : "key", "key" : "a \\"b\\" \\\\ c" }'` gives `b'a "b" \\ c'`
- `b'x\n{"y":"x"}'` gives `b'?'`
- `b'n\n{"m":"\\"n\\":\\"no\\"","n":"yes\\nyes"}'` gives `b'yes\nyes'`
- `b'q\n{}'` gives `b'?'`

## W3

Write a program that sorts lines. Every line of the input ends with a line break (10). There are at most 60 lines, and a line can be empty. Write the same lines in ascending order, comparing them byte by byte as unsigned values. A line that is the start of another comes first. Every output line ends with a line break.

- `b'pear\napple\nfig\n'` gives `b'apple\nfig\npear\n'`
- `b'b\n\nab\na\n'` gives `b'\na\nab\nb\n'`
- `b'x\n'` gives `b'x\n'`
- `b'aa\na\naa\n'` gives `b'a\naa\naa\n'`

## W4

Write a program that unpacks data. The input is a row of pieces. A piece starts with a byte n. If n is below 128, the next n + 1 bytes are copied to the output. If n is 128 or more, one byte k follows, and n - 125 bytes are copied from what has already been written, starting k + 1 bytes before its end. This copy may run into bytes it has just written: with k = 0 the last byte is repeated. The unpacked data is at most 3000 bytes. Write it out.

- `b'\x04hello'` gives `b'hello'`
- `b'\x00a\x80\x00'` gives `b'aaaa'`
- `b'\x02abc\x85\x02\x01!?'` gives `b'abcabcabcab!?'`
- `b'\x01xy\xff\x01'` gives `b'xyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxyxy'`

## E1

Change the program so that it does not count empty rows. A row is empty if it has no bytes at all, so a line break at the very start, or right after another line break that ended a row, ends an empty row. A row that holds only a pair of quotes is not empty. Everything else stays the same.

The program to change is `E1-original.hn`.

- `b'a,b\n\nc\n'` gives `2`
- `b'\n\n'` gives `0`
- `b'"x\n\ny"\n\n\nz'` gives `2`
- `b'""\n\n'` gives `1`

## E2

Change the program in two ways. It now waits 8 runs between switches, not 5. And it protects against frost: below 5.0 degrees, with a working sensor, a heater that is off switches on at once even while waiting, and then waits 8 runs as after any switch. Everything else stays the same, so the wait also counts down in runs below 5.0 degrees where the heater is already on.

The program to change is `E2-original.hn`.

- readings in tenths of a degree, one run each with the state kept: `[200, 180, 230, 230, 230, 230, 230, 230, 230, 230, 230, 230]` gives `[0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0]`
- readings in tenths of a degree, one run each with the state kept: `[180, 230, 230, 230, 230, 230, 230, 230, 230, 230, 40, 230, -500, 40, 49, 50]` gives `[1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 0, 1, 1, 1]`

## D1

Write a program that counts words in files. Every line of the input is the name of a file and ends with a line break. There are at most 20 files of at most 4000 bytes. A word is a run of the letters a to z and A to Z, and case does not matter: "The" and "the" are the same word. Any other byte ends a word. For each file write its name, a space and how many different words it has. If the file cannot be read, write a ? in place of the number. Then write total, a space and how many different words there are in all files together. Every output line ends with a line break. The program may read files (--read files).

- `b'one.txt\ntwo.txt\n'` gives `b'one.txt 5\ntwo.txt 4\ntotal 8\n'`
- `b'no.txt\ntwo.txt\n'` gives `b'no.txt ?\ntwo.txt 4\ntotal 4\n'`
- `b''` gives `b'total 0\n'`

The folder `files` has the files for the examples.

## D2

Write a program that turns CSV into JSON. The first row holds names. Fields stand between commas and rows end with a line break. A field in quotes can hold commas, line breaks and, written twice, quotes. Every row has as many fields as the first. Names are different from each other. Write one JSON array with an object for each further row, all values as strings, with no spaces between the parts, then a line break. In JSON strings write a quote as \", a backslash as \\ and a line break as \n. All other bytes stay as they are, and none of them is below 32.

- `b'a,b\n1,2\n3,x\n'` gives `b'[{"a":"1","b":"2"},{"a":"3","b":"x"}]\n'`
- `b'n,"q ""x"""\n"a,b","line\nbreak"\n'` gives `b'[{"n":"a,b","q \\"x\\"":"line\\nbreak"}]\n'`
- `b'k\n"back\\slash"\n""\n'` gives `b'[{"k":"back\\\\slash"},{"k":""}]\n'`
- `b'a,b\n'` gives `b'[]\n'`
