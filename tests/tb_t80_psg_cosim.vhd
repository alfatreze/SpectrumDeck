-- SPDX-License-Identifier: MIT
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;
use std.env.all;
entity tb_t80_psg_cosim is end;
architecture test of tb_t80_psg_cosim is
 signal clk : std_logic:='0';
 signal request_resetn,resetn,p,n,waitn,dirset : std_logic:='0';
 signal release_pipe : std_logic_vector(2 downto 0):=(others=>'0');
 type bytes is array(0 to 1) of std_logic_vector(7 downto 0);
 type words is array(0 to 1) of std_logic_vector(15 downto 0);
 type images is array(0 to 1) of std_logic_vector(211 downto 0);
 signal a : words;
 signal dout,di,psg,instruction_di : bytes;
 signal registers : images;
 signal restore : std_logic_vector(211 downto 0):=(others=>'0');
 signal m1,mreq,iorq,rd,wr,rfsh,halt,busack,capture : std_logic_vector(0 to 1);
 signal psg_nmi_reset : std_logic:='0';
 type mem_image is array(natural range <>) of std_logic_vector(7 downto 0);
 constant rom : mem_image := (ROM_BYTES);
 function memory(address : std_logic_vector(15 downto 0)) return std_logic_vector is
  variable i : integer:=to_integer(unsigned(address));
 begin
  if i<=rom'high then return rom(i);else return x"00";end if;
 end;
 impure function selected(i : integer) return boolean is
 begin
  return mreq(i)='1' and iorq(i)='0' and rd(i)='0' and m1(i)='1' and a(i)(15)='1' and a(i)(14)='1' and a(i)(1)='0';
 end;
 function bit_value(b : std_logic) return integer is
 begin
  if b='1' then return 1;else return 0;end if;
 end;
begin
 clk<=not clk after 5 ns;
 reset_release: process(clk,request_resetn)
 begin
  if request_resetn='0' then release_pipe<=(others=>'0');
  elsif rising_edge(clk) then release_pipe<=release_pipe(1 downto 0)&'1';end if;
 end process;
 resetn<=release_pipe(2);
 reset_on_fetch: process(clk)
 begin
  if rising_edge(clk) then
   if m1(0)='0' and mreq(0)='0' and a(0)=x"0066" then psg_nmi_reset<='1';else psg_nmi_reset<='0';end if;
  end if;
 end process;
 cores: for i in 0 to 1 generate
  di(i)<=memory(a(i)) when mreq(i)='0' else psg(i) when selected(i) else x"ff";
  instruction_di(i)<=memory(a(i)) when mreq(i)='0' else x"ff";
  cpu: entity work.T80pa generic map(InstructionBus=>1) port map(RESET_n=>resetn,CLK=>clk,CEN_p=>p,CEN_n=>n,WAIT_n=>waitn,
   INT_n=>'1',NMI_n=>'1',BUSRQ_n=>'1',M1_n=>m1(i),MREQ_n=>mreq(i),IORQ_n=>iorq(i),RD_n=>rd(i),WR_n=>wr(i),
   RFSH_n=>rfsh(i),HALT_n=>halt(i),BUSAK_n=>busack(i),A=>a(i),DI=>di(i),DO=>dout(i),REG=>registers(i),DIRSet=>dirset,DIR=>restore,
   INSTRUCTION_DI=>instruction_di(i),TEST_CAPTURE=>capture(i));
 end generate;
 coordinator: process
  variable line_out,line_in : line;
  variable value0,value1,ack : integer;
  variable selected_reads : integer:=0;
  variable noise : unsigned(31 downto 0):=x"67284195";
 begin
  waitn<='1';
  for edge in 0 to 16000 loop
   wait until falling_edge(clk);
   noise:=noise(30 downto 0)&(noise(31) xor noise(21) xor noise(1) xor noise(0));
   if edge<256 or (edge>=8191 and edge<8447) then request_resetn<='0';else request_resetn<='1';end if;
   p<='1';n<='1';waitn<='1';dirset<='0';
   if edge>=12000 then
    waitn<=noise(0);
    if edge mod 127<8 then p<='0';n<='0';end if;
    if edge mod 997=0 then dirset<='1';end if;
   end if;
   restore(79 downto 64)<=x"0000";
   wait for 1 ns;
   write(line_out,string'("B "));write(line_out,bit_value(not request_resetn or psg_nmi_reset));
   write(line_out,string'(" "));write(line_out,bit_value(not p));
   for i in 0 to 1 loop
    write(line_out,string'(" "));write(line_out,bit_value(a(i)(15) and not a(i)(1) and not iorq(i) and not wr(i) and m1(i)));
    write(line_out,string'(" "));write(line_out,bit_value(a(i)(14)));
    write(line_out,string'(" "));write(line_out,to_integer(unsigned(dout(i))));
    write(line_out,string'(" "));write(line_out,bit_value(capture(i)));
    write(line_out,string'(" "));if selected(i) then write(line_out,1);else write(line_out,0);end if;
   end loop;
   writeline(output,line_out);flush(output);
   readline(input,line_in);read(line_in,value0);read(line_in,value1);
   psg(0)<=std_logic_vector(to_unsigned(value0,8));psg(1)<=std_logic_vector(to_unsigned(value1,8));
   if capture(0)='1' and selected(0) then
    selected_reads:=selected_reads+1;
    assert value0=value1 report "Registered PSG changed selected CPU read" severity failure;
   end if;
   wait until rising_edge(clk);wait for 1 ns;
   if resetn='1' then
    assert registers(0)=registers(1) report "PSG pipeline changed CPU register image" severity failure;
    assert a(0)=a(1) and dout(0)=dout(1) report "PSG pipeline changed CPU address/write data" severity failure;
    assert m1(0)=m1(1) and mreq(0)=mreq(1) and iorq(0)=iorq(1) and rd(0)=rd(1) and wr(0)=wr(1) report "PSG pipeline changed bus controls" severity failure;
   end if;
   write(line_out,string'("A "));write(line_out,edge);writeline(output,line_out);flush(output);
   readline(input,line_in);read(line_in,ack);
  end loop;
  assert selected_reads>64 report "Selected PSG read coverage missing" severity failure;
  report "PASS PSG_COSIM edges=16001 selected_reads="&integer'image(selected_reads);
  stop;wait;
 end process;
end;
