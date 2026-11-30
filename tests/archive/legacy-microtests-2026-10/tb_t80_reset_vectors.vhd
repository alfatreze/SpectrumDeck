-- SPDX-License-Identifier: MIT
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use ieee.std_logic_textio.all;
use std.textio.all;
use std.env.all;
entity tb_t80_reset_vectors is end entity;
architecture test of tb_t80_reset_vectors is
 signal clk : std_logic := '0';
 signal resetn,dirset : std_logic := '0';
 signal registers,restore : std_logic_vector(211 downto 0) := (others=>'0');
 signal a : std_logic_vector(15 downto 0);
 signal dout : std_logic_vector(7 downto 0);
 signal m1,mreq,iorq,rd,wr,rfsh,halt,busack : std_logic;
begin
 clk<=not clk after 5 ns;
 cpu: entity work.T80pa port map(RESET_n=>resetn,CLK=>clk,CEN_p=>'0',CEN_n=>'0',WAIT_n=>'1',
 INT_n=>'1',NMI_n=>'1',BUSRQ_n=>'1',M1_n=>m1,MREQ_n=>mreq,IORQ_n=>iorq,RD_n=>rd,WR_n=>wr,
 RFSH_n=>rfsh,HALT_n=>halt,BUSAK_n=>busack,A=>a,DI=>x"00",DO=>dout,REG=>registers,DIRSet=>dirset,DIR=>restore);
 replay: process
  file vectors : text open read_mode is "t80-reset-vectors.txt";
  variable row : line;
  variable ready,request,edges,accepted : integer:=0;
  variable snapshot : std_logic_vector(211 downto 0);
  variable expected_pc : std_logic_vector(15 downto 0):=x"0000";
 begin
  while not endfile(vectors) loop
   readline(vectors,row);read(row,ready);read(row,request);hread(row,snapshot);
   wait until falling_edge(clk);
   if ready=0 then resetn<='0';else resetn<='1';end if;
   if request=0 then dirset<='0';else dirset<='1';end if;
   restore<=snapshot;
   wait until rising_edge(clk);wait for 1 ns;edges:=edges+1;
   if ready=0 then
    expected_pc:=x"0000";
    assert registers(79 downto 64)=expected_pc report "Reset did not dominate production restore trace" severity failure;
    assert rd='1' and wr='1' and mreq='1' and iorq='1' report "Bus not idle during reset" severity failure;
   elsif request=1 then
    accepted:=accepted+1;expected_pc:=snapshot(79 downto 64);
    assert registers(79 downto 48)=snapshot(79 downto 48) and registers(15 downto 0)=snapshot(15 downto 0)
      report "Production snapshot restore failed after qualified release" severity failure;
   else
    assert registers(79 downto 64)=expected_pc report "Paused CPU lost restored/reset PC" severity failure;
   end if;
  end loop;
  assert accepted>=4 report "Insufficient accepting CPU restore edges" severity failure;
  report "PASS production reset/loader vectors through actual T80: edges="&integer'image(edges)&" accepting_restores="&integer'image(accepted);
  stop;wait;
 end process;
end architecture;
