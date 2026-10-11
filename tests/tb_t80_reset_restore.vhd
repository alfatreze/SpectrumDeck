-- SPDX-License-Identifier: MIT
-- Actual T80/T80pa interface test; no modeled replacement CPU.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.env.all;
entity tb_t80_reset_restore is end entity;
architecture test of tb_t80_reset_restore is
 signal clk : std_logic := '0';
 signal resetn,cp,cn,waitn,dirset : std_logic := '0';
 signal a : std_logic_vector(15 downto 0);
 signal registers,restore : std_logic_vector(211 downto 0) := (others=>'0');
 signal m1,mreq,iorq,rd,wr,rfsh,halt,busack : std_logic;
 signal dout : std_logic_vector(7 downto 0);
begin
 clk <= not clk after 5 ns;
 cpu: entity work.T80pa port map(RESET_n=>resetn,CLK=>clk,CEN_p=>cp,CEN_n=>cn,WAIT_n=>waitn,
 INT_n=>'1',NMI_n=>'1',BUSRQ_n=>'1',M1_n=>m1,MREQ_n=>mreq,IORQ_n=>iorq,RD_n=>rd,WR_n=>wr,
 RFSH_n=>rfsh,HALT_n=>halt,BUSAK_n=>busack,A=>a,DI=>x"00",DO=>dout,REG=>registers,DIRSet=>dirset,DIR=>restore);
 stimulus: process
  variable fetched : boolean;
  procedure edge is begin wait until rising_edge(clk);wait for 1 ns;end procedure;
 begin
  waitn<='1';
  for i in 1 to 4 loop edge;end loop;
  assert registers(79 downto 64)=x"0000" and registers(63 downto 48)=x"ffff" severity failure;
  assert rd='1' and wr='1' and mreq='1' and iorq='1' report "Wrapper strobes active during reset" severity failure;
  restore(79 downto 64)<=x"4123";restore(63 downto 48)<=x"cafe";restore(15 downto 0)<=x"2c7b";
  -- A snapshot restore during asserted CPU reset is discarded even with CE off.
  dirset<='1';for i in 1 to 4 loop edge;end loop;
  assert registers(79 downto 64)=x"0000" report "Reset did not dominate DIRSet" severity failure;
  resetn<='1';
  for i in 1 to 4 loop edge;end loop;
  assert registers(79 downto 64)=x"4123" and registers(63 downto 48)=x"cafe" and registers(15 downto 0)=x"2c7b"
   report "Snapshot restore failed with guest enables disabled" severity failure;
  dirset<='0';for i in 1 to 4 loop edge;end loop;
  assert registers(79 downto 64)=x"4123" report "Paused CPU changed restored PC" severity failure;
  cp<='1';cn<='1';fetched:=false;
  for i in 1 to 100 loop
   edge;
   if m1='0' and mreq='0' and rd='0' then
    assert a=x"4123" report "First post-restore instruction address wrong" severity failure;
    fetched:=true;exit;
   end if;
  end loop;
  assert fetched report "No post-restore instruction fetch" severity failure;
  -- Asynchronous architectural reset, followed by synchronous wrapper reset.
  wait until falling_edge(clk);wait for 2 ns;resetn<='0';cp<='0';cn<='0';wait for 1 ns;
  assert registers(79 downto 64)=x"0000" report "Architectural reset requires CPU enable" severity failure;
  edge;
  assert rd='1' and wr='1' and mreq='1' and iorq='1' report "Wrapper failed reset with enables off" severity failure;
  report "PASS actual T80/T80pa: reset dominates restore, CE-off restore retained, first snapshot fetch, asynchronous architectural and synchronous bus reset";
  stop;wait;
 end process;
end architecture;
