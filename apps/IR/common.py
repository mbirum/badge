from badgeware import screen


def get_screen_char_limit():
    string = "a"
    width = 1
    while width < 160:
        w, h = screen.measure_text(string)
        width = w
        string = f'a{string}'
    return len(string)


def wrap_print(text, x = 2, y = 2):
    limit = get_screen_char_limit()
    lines = text.splitlines()
    for line in lines:
        newline = ""
        char_index = 1
        for char in line:
            newline = f'{newline}{char}'
            if char_index >= limit:
                newline = f'{newline}\n'
                char_index = 1
            char_index = char_index + 1
        sublines = newline.splitlines()
        for subline in sublines:
            _, h = screen.measure_text(subline)
            screen.text(subline, x, y)
            y += h * 0.8