library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.env.all;
entity tb_t80_register_writeback is end;
architecture test of tb_t80_register_writeback is
 signal clk,cen,weh,wel,restore,mode,down : std_logic := '0';
 signal aa,ab,ac : std_logic_vector(2 downto 0) := "000";
 signal hi,lo,refhi,reflo : std_logic_vector(7 downto 0) := (others=>'0');
 signal dir,oldregs,newregs : std_logic_vector(127 downto 0) := (others=>'0');
 signal oldout,newout : std_logic_vector(47 downto 0);
 signal selected : unsigned(15 downto 0);
begin
 selected <= unsigned(oldregs(to_integer(unsigned(aa))*16+15 downto to_integer(unsigned(aa))*16));
 process(all)
  variable result : unsigned(15 downto 0);
 begin
  if down='1' then result:=selected-1; else result:=selected+1;end if;
  refhi<=hi;reflo<=lo;
  if mode='1' then refhi<=std_logic_vector(result(15 downto 8));reflo<=std_logic_vector(result(7 downto 0));end if;
 end process;
 original: entity work.T80_Reg port map(clk,cen,weh,wel,aa,ab,ac,refhi,reflo,
   oldout(47 downto 40),oldout(39 downto 32),oldout(31 downto 24),oldout(23 downto 16),oldout(15 downto 8),oldout(7 downto 0),oldregs,restore,dir);
 candidate: entity work.T80_Reg_WB port map(IDSelect=>mode,IDDown=>down,Clk=>clk,CEN=>cen,WEH=>weh,WEL=>wel,AddrA=>aa,AddrB=>ab,AddrC=>ac,DIH=>hi,DIL=>lo,
 DOAH=>newout(47 downto 40),DOAL=>newout(39 downto 32),DOBH=>newout(31 downto 24),DOBL=>newout(23 downto 16),DOCH=>newout(15 downto 8),DOCL=>newout(7 downto 0),DOR=>newregs,DIRSet=>restore,DIR=>dir);
 process
  variable cases : natural:=0;
  variable image : std_logic_vector(127 downto 0);
  function bitval(n,b:natural) return std_logic is
  begin if (n/(2**b)) mod 2=1 then return '1';else return '0';end if;end;
  procedure edge is
  begin
   wait for 5 ns;clk<='1';wait for 5 ns;
   assert oldregs=newregs and oldout=newout report "Register writeback or restore mismatch" severity failure;
   cases:=cases+1;clk<='0';wait for 1 ns;
  end;
  procedure seed(value,bank:natural) is
  begin
   for r in 0 to 7 loop image(r*16+15 downto r*16):=std_logic_vector(to_unsigned((value+7919*r+bank*37) mod 65536,16));end loop;
   image(bank*16+15 downto bank*16):=std_logic_vector(to_unsigned(value,16));
   dir<=image;restore<='1';cen<='0';edge;restore<='0';
  end;
 begin
  -- All 16-bit words and both directions, actual full-byte writes.
  for value in 0 to 65535 loop
   for direction in 0 to 1 loop
    aa<="011";ab<="110";ac<="001";seed(value,3);
    cen<='1';weh<='1';wel<='1';mode<='1';down<=bitval(direction,0);edge;
   end loop;
  end loop;
  report "PASS 131072 exhaustive actual-register arithmetic writes";
  -- Every control combination at every bank; independent read ports sweep all banks.
  -- CEN, WEH, WEL, restore, operation and direction include partial-byte and restore conflicts.
  for corner in 0 to 15 loop
   for bank in 0 to 7 loop
    for controls in 0 to 63 loop
     aa<=std_logic_vector(to_unsigned(bank,3));ab<=std_logic_vector(to_unsigned(controls mod 8,3));ac<=std_logic_vector(to_unsigned((controls/8) mod 8,3));
     seed((2**corner-1) mod 65536,bank);
     cen<=bitval(controls,0);weh<=bitval(controls,1);wel<=bitval(controls,2);
     restore<=bitval(controls,3);mode<=bitval(controls,4);down<=bitval(controls,5);
     hi<=std_logic_vector(to_unsigned((controls*17+corner) mod 256,8));lo<=std_logic_vector(to_unsigned((controls*29+corner) mod 256,8));
     dir<=not image;edge;
    end loop;
   end loop;
  end loop;
  report "PASS 8192 full control/bank/partial-write/restore combinations";
  report "PASS edges="&integer'image(cases);stop;wait;
 end process;
end;
