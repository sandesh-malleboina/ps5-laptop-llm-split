# When something fails

1. Look at the last lines of the error only (add  2>&1 | tail -20). Find the file and line it names.
2. Read only that part of the file (start_line and end_line), not the whole file.
3. Make the smallest change that fixes it, with edit_file.
4. Run the same test again.
5. Same error twice? Stop. Tell the user the command, the error line and what you tried.

Never rewrite a whole file to fix one line, never add features while fixing, and never run the same command again unchanged hoping for a different result.
