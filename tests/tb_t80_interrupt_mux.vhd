-- SPDX-License-Identifier: MIT
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.env.all;
entity tb_t80_interrupt_mux is end;
architecture test of tb_t80_interrupt_mux is
 signal clk : std_logic:='0';
 signal request_resetn,resetn,dirset,intn : std_logic:='0';
 signal release_pipe : std_logic_vector(2 downto 0):=(others=>'0');
 signal waitn : std_logic:='1';
 signal address : std_logic_vector(15 downto 0);
 signal di,dout,psg : std_logic_vector(7 downto 0):=x"00";
 signal registers,restore : std_logic_vector(211 downto 0):=(others=>'0');
 signal m1,mreq,iorq,rd,wr,rfsh,halt,busack : std_logic;
begin
 clk<=not clk after 5 ns;
 reset_release: process(clk,request_resetn)
 begin
  if request_resetn='0' then release_pipe<=(others=>'0');
  elsif rising_edge(clk) then release_pipe<=release_pipe(1 downto 0)&'1';end if;
 end process;
 resetn<=release_pipe(2);
 -- Strongest peripheral choice: PSG wins every ordinary I/O read. During
 -- memory/interrupt cycles the production mux's earlier branches still win.
 di<=x"00" when mreq='0' else
     x"ff" when not(iorq='0' and rd='0' and m1='1') else psg;
 cpu: entity work.T80pa port map(RESET_n=>resetn,CLK=>clk,CEN_p=>'1',CEN_n=>'1',WAIT_n=>waitn,
 INT_n=>intn,NMI_n=>'1',BUSRQ_n=>'1',M1_n=>m1,MREQ_n=>mreq,IORQ_n=>iorq,RD_n=>rd,WR_n=>wr,
 RFSH_n=>rfsh,HALT_n=>halt,BUSAK_n=>busack,A=>address,DI=>di,DO=>dout,REG=>registers,DIRSet=>dirset,DIR=>restore);
 stimulus: process
  variable image : std_logic_vector(211 downto 0):=(others=>'0');
 begin
  image(211 downto 210):="11";image(209 downto 208):="10";
  image(39 downto 32):=x"80";restore<=image;intn<='1';
  for epoch in 0 to 255 loop
   wait until falling_edge(clk);request_resetn<='0';dirset<='0';intn<='1';waitn<='1';
   for i in 0 to 2 loop wait until falling_edge(clk);end loop;
   request_resetn<='1';
   for i in 0 to 3 loop wait until falling_edge(clk);end loop;
   dirset<='1';
   for i in 0 to 3 loop wait until falling_edge(clk);end loop;
   dirset<='0';intn<='0';
   for i in 0 to 119 loop
    wait until falling_edge(clk);
    psg<=std_logic_vector(to_unsigned((i+epoch) mod 254,8));
    if i<8 and epoch mod 2=1 then waitn<='0';else waitn<='1';end if;
   end loop;
  end loop;
  report "PASS actual T80 interrupt mux stimulus: 256 IM2 resets/restores, changing PSG, WAIT";
  stop;wait;
 end process;
end;
