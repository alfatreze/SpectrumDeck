-- SPDX-License-Identifier: MIT
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.env.all;
entity tb_t80_instruction_paths is end;
architecture test of tb_t80_instruction_paths is
 signal clk : std_logic:='0';
 signal request_resetn,resetn,p,n,waitn,dirset,busrq : std_logic:='0';
 signal release_pipe : std_logic_vector(2 downto 0):=(others=>'0');
 signal address : std_logic_vector(15 downto 0);
 signal di,dout : std_logic_vector(7 downto 0);
 signal registers,restore : std_logic_vector(211 downto 0):=(others=>'0');
 signal m1,mreq,iorq,rd,wr,rfsh,halt,busack : std_logic;
begin
 clk<=not clk after 5 ns;
 -- Model the integrated asynchronously asserted, three-edge released CPU reset.
 reset_release: process(clk,request_resetn)
 begin
  if request_resetn='0' then release_pipe<=(others=>'0');
  elsif rising_edge(clk) then release_pipe<=release_pipe(1 downto 0)&'1';end if;
 end process;
 resetn<=release_pipe(2);
 -- Short arithmetic loop exercises the MCycle/F cone rather than only NOP.
 with address(3 downto 0) select di<=
  x"01" when x"0", x"03" when x"1", x"03" when x"2", -- LD BC,0303
  x"21" when x"3", x"00" when x"4", x"01" when x"5", -- LD HL,0100
  x"23" when x"6", x"2b" when x"7", x"09" when x"8", -- INC/DEC HL,ADD HL,BC
  x"10" when x"9", x"fb" when x"a", -- DJNZ to INC HL
  x"af" when x"b", x"c6" when x"c", x"01" when x"d", -- XOR A,ADD A,1
  x"18" when x"e", x"f0" when others; -- JR to zero

 cpu: entity work.T80pa port map(RESET_n=>resetn,CLK=>clk,CEN_p=>p,CEN_n=>n,WAIT_n=>waitn,
 INT_n=>'1',NMI_n=>'1',BUSRQ_n=>busrq,M1_n=>m1,MREQ_n=>mreq,IORQ_n=>iorq,RD_n=>rd,WR_n=>wr,
 RFSH_n=>rfsh,HALT_n=>halt,BUSAK_n=>busack,A=>address,DI=>di,DO=>dout,REG=>registers,DIRSet=>dirset,DIR=>restore);
 stimulus: process
  variable noise : unsigned(31 downto 0):=x"34165210";
  variable reads : integer:=0;
  variable previous_flags : std_logic_vector(7 downto 0):=x"ff";
  variable flag_changes : integer:=0;
 begin
  busrq<='1';waitn<='1';
  for i in 0 to 40000 loop
   wait until falling_edge(clk);
   noise:=noise(30 downto 0)&(noise(31) xor noise(21) xor noise(1) xor noise(0));
   if i<8 or i mod 997=0 then request_resetn<='0';else request_resetn<='1';end if;
   if i<20000 then p<='1';n<='1';waitn<='1';busrq<='1';dirset<='0';
   elsif i<24000 then p<='0';n<='0';waitn<=noise(0);busrq<='1';dirset<=noise(1);
   else p<=noise(0);n<=noise(1);waitn<=noise(2);busrq<=noise(3);dirset<=noise(4) and noise(5);end if;
   restore(79 downto 64)<=x"0000";restore(15 downto 0)<=x"557b";
   wait until rising_edge(clk);wait for 1 ns;
   if m1='0' and mreq='0' and rd='0' then reads:=reads+1;end if;
   if registers(15 downto 8)/=previous_flags then flag_changes:=flag_changes+1;end if;
   previous_flags:=registers(15 downto 8);
  end loop;
  assert reads>100 and flag_changes>100 report "Arithmetic/cadence coverage missing" severity failure;
  report "PASS actual T80 instruction paths: 40001 edges, arithmetic fetch samples="&integer'image(reads)&" flag changes="&integer'image(flag_changes)&"; simultaneous enables, pause, WAIT, BUSRQ, DIRSet and repeated reset";
  stop;wait;
 end process;
end;
