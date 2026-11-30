#!/usr/bin/env python3
"""Direct one-hot ID16 bank selection, retaining r4 bank-local writeback."""
from prepare_t80_register_writeback import cpu_transform as write_cpu, reg_transform as write_reg, pack_transform as write_pack
from prepare_t80_control_cone import NEW as OLD_READ

PORT = "\t\tIDSelect : in std_logic := '0';"
READ_PORT = "\t\tIDReadSelect : in std_logic_vector(7 downto 0);"
VALUE_PORT = "\t\tID16Value : out std_logic_vector(15 downto 0);"
OLD_ASSIGN = "\tID16Value <= bank_inc(to_integer(unsigned(AddrA))) when IDDown/='1' else bank_dec(to_integer(unsigned(AddrA)));"
ONEHOT_DECL = '''
    function sd_addr_onehot(a : std_logic_vector(2 downto 0)) return std_logic_vector is
        variable r : std_logic_vector(7 downto 0) := (others => '0');
    begin
        case a is
            when "000" => r(0):='1'; when "001" => r(1):='1';
            when "010" => r(2):='1'; when "011" => r(3):='1';
            when "100" => r(4):='1'; when "101" => r(5):='1';
            when "110" => r(6):='1'; when others => r(7):='1';
        end case;
        return r;
    end function;
    signal sd_reg_read_select : std_logic_vector(7 downto 0);
'''

def reg_transform(text):
    text=write_reg(text)
    iddown="\t\tIDDown : in std_logic := '0';"
    assert text.count(PORT)==1 and text.count(iddown)==1 and VALUE_PORT not in text and OLD_ASSIGN not in text
    text=text.replace(iddown,iddown+"\n"+READ_PORT+"\n"+VALUE_PORT)
    anchor="\n\tDOAH <= RegsH(to_integer(unsigned(AddrA)));"
    assert text.count(anchor)==1
    reductions=[]
    for bit in range(16):
        reductions.append(f"    ID16Inc({bit}) <= " + " or ".join(f"(bank_inc({bank})({bit}) and IDReadSelect({bank}))" for bank in range(8)) + ";")
        reductions.append(f"    ID16Dec({bit}) <= " + " or ".join(f"(bank_dec({bank})({bit}) and IDReadSelect({bank}))" for bank in range(8)) + ";")
    declaration="\n signal ID16Inc, ID16Dec : std_logic_vector(15 downto 0);\n"
    text=text.replace("\nbegin\n",declaration+"\nbegin\n",1)
    return text.replace(anchor,"\n"+"\n".join(reductions)+"\n    ID16Value <= ID16Inc when IDDown/='1' else ID16Dec;"+anchor)

def pack_transform(text):
    text=write_pack(text)
    iddown="\t\tIDDown : in std_logic := '0';"
    assert text.count(PORT)==1 and text.count(iddown)==1 and READ_PORT not in text
    return text.replace(iddown,iddown+"\n"+READ_PORT+"\n"+VALUE_PORT)

def cpu_transform(text):
    text=write_cpu(text)
    assert text.count(OLD_READ)==1 and text.count("\nbegin\n")==1
    text=text.replace(OLD_READ,"    ID16 <= signed(RegID16);")
    dor="\tsignal DOR                  : std_logic_vector(127 downto 0);"
    assert text.count(dor)==1
    text=text.replace(dor,dor+"\n\tsignal RegID16 : std_logic_vector(15 downto 0);")
    text=text.replace("\nbegin\n",ONEHOT_DECL+"\nbegin\n",1)
    # Mirrors the exact ordered RegAddrA alternatives, but emits one-hot branch
    # values directly so the ID16 path need not encode then decode the address.
    addr_logic='''
    sd_reg_read_select <=
        sd_addr_onehot(Alternate & IncDec_16(1 downto 0)) when (TState = 2 or (TState = 3 and MCycle = "001" and IncDec_16(2) = '1')) and XY_State = "00" else
        sd_addr_onehot(XY_State(1) & "11") when (TState = 2 or (TState = 3 and MCycle = "001" and IncDec_16(2) = '1')) and IncDec_16(1 downto 0) = "10" else
        sd_addr_onehot(Alternate & "10") when ExchangeDH = '1' and TState = 3 else
        sd_addr_onehot(Alternate & "01") when (ExchangeDH = '1' or I_MULU = '1') and TState = 4 else
        sd_addr_onehot(Alternate & "10") when ExchangeWH = '1' and XY_State = "00" and TState = 4 else
        sd_addr_onehot(XY_State(1) & "11") when ExchangeWH = '1' and TState = 4 else
        sd_addr_onehot("010") when LDHLSP = '1' and TState = 4 else
        sd_addr_onehot(RegAddrA_r);
'''
    anchor="\tRegAddrB <="
    assert text.count(anchor)==1
    text=text.replace(anchor,addr_logic+"\n"+anchor)
    port="IDDown => IncDec_16(3),"
    assert text.count(port)==1
    return text.replace(port,port+"\n\t\t\tIDReadSelect => sd_reg_read_select,\n\t\t\tID16Value => RegID16,")

