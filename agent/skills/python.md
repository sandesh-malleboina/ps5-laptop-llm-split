# Python work

- Standard library only: nothing else is installed and there is no pip.
- One folder per project with a main file and a test file.
- Quick syntax check: python3 -m py_compile file.py
- Tests: plain asserts in test_NAME.py that print "ok" at the end. Run: python3 test_NAME.py
- A program that waits for input or never ends: run it as  timeout 5 python3 file.py  or feed it input with  printf 'a\nb\n' | python3 file.py
- Your programs have no screen: no tkinter, no pygame. For anything the user should see or play, make a browser page (see web-game.md) and use show.
