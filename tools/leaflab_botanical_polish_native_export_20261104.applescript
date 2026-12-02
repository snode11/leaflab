-- Operates only on an explicitly named private validation copy.
-- Never saves, closes, activates or enumerates the user's other documents.
on run argv
    if (count of argv) is not 3 then error "Need private PPTX path, unique document name, new PDF path"
    set inputPath to item 1 of argv
    set expectedName to item 2 of argv
    set outputPath to item 3 of argv
    set inputFile to POSIX file inputPath as alias
    set outputFile to POSIX file outputPath
    with timeout of 55 seconds
        tell application "Microsoft PowerPoint"
            set countBefore to count of presentations
            if exists presentation expectedName then error "Validation copy already open; inspect instead of reopening"
            open inputFile
            set validationDeck to presentation expectedName
            set actualName to name of validationDeck
            if actualName is not expectedName then error "Wrong validation document"
            set pageCount to count of slides of validationDeck
            if pageCount is not 32 then error "Native slide count is not32"
            save validationDeck in outputFile as save as PDF
            close validationDeck saving no
            set countAfter to count of presentations
            return "PowerPoint version=" & version & "; slides=" & pageCount & "; documents-before=" & countBefore & "; documents-after=" & countAfter & "; private-validation-copy-closed=yes"
        end tell
    end timeout
end run
