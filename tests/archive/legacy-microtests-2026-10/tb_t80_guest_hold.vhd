-- SPDX-License-Identifier: MIT
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;
use std.env.all;
entity tb_t80_guest_hold is end entity;
architecture test of tb_t80_guest_hold is
 signal clk : std_logic := '0';
 signal resetn : std_logic := '0';
 signal registers,restore : std_logic_vector(211 downto 0) := (others=>'0');
 signal a : std_logic_vector(15 downto 0);
 signal dout : std_logic_vector(7 downto 0);
 signal m1,mreq,iorq,rd,wr,rfsh,halt,busack : std_logic;
begin
 clk<=not clk after 5 ns;
 cpu: entity work.T80pa port map(RESET_n=>resetn,CLK=>clk,CEN_p=>'1',CEN_n=>'1',WAIT_n=>'1',
 INT_n=>'1',NMI_n=>'1',BUSRQ_n=>'1',M1_n=>m1,MREQ_n=>mreq,IORQ_n=>iorq,RD_n=>rd,WR_n=>wr,
 RFSH_n=>rfsh,HALT_n=>halt,BUSAK_n=>busack,A=>a,DI=>x"00",DO=>dout,REG=>registers,DIRSet=>'0',DIR=>restore);
 replay: process
  file vectors : text open read_mode is "guest-reset-vectors.txt";
  variable row : line;
  variable ready,previous,edges,fetches,starts : integer:=0;
  variable first_fetch : boolean:=true;
 begin
  while not endfile(vectors) loop
   readline(vectors,row);read(row,ready);
   wait until falling_edge(clk);
   if ready=0 then resetn<='0';else resetn<='1';end if;
   wait until rising_edge(clk);wait for 1 ns;edges:=edges+1;
   if ready=0 then
    first_fetch:=true;
    assert registers(79 downto 64)=x"0000" report "Held guest PC advanced" severity failure;
    assert rd='1' and wr='1' and mreq='1' and iorq='1' report "Held guest bus not idle" severity failure;
   else
    if previous=0 then starts:=starts+1;end if;
    if m1='0' and mreq='0' and rd='0' then
     fetches:=fetches+1;
     if first_fetch then assert a=x"0000" report "First qualified guest fetch not reset vector" severity failure;first_fetch:=false;end if;
    end if;
   end if;
   previous:=ready;
  end loop;
  assert edges>=500 and starts=2 and fetches>=10 report "Insufficient actual guest reset/run coverage" severity failure;
  report "PASS actual T80 guest interlock replay: reset PC/bus held, two qualified starts from zero, fetches="&integer'image(fetches);
  stop;wait;
 end process;
end architecture;
