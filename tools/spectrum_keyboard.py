"""Logical pressed-key matrix; adapter electrical translation is explicit."""
ROWS=(('CAPS_SHIFT','Z','X','C','V'),('A','S','D','F','G'),('Q','W','E','R','T'),
      ('1','2','3','4','5'),('0','9','8','7','6'),('P','O','I','U','Y'),
      ('ENTER','L','K','J','H'),('SPACE','SYMBOL_SHIFT','M','N','B'))
KEYS=tuple(key for row in ROWS for key in row)

def key_ids(names):
    if len(set(names))!=len(names) or any(name not in KEYS for name in names):raise ValueError('keyboard keys')
    return [KEYS.index(name) for name in names]

def read_port(pressed,address):
    if any(type(key) is not int or not 0<=key<40 for key in pressed):raise ValueError('matrix key')
    if type(address) is not int or not 0<=address<=65535:raise ValueError('port address')
    value=31
    for row in range(8):
        if not (address>>(8+row)&1):
            bits=sum(1<<bit for bit in range(5) if row*5+bit in pressed)
            value &= 31^bits
    return value
