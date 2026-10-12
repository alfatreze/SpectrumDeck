-- SPDX-License-Identifier: MIT
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.env.all;
entity tb_sd_displacement_nibble is end;
architecture proof of tb_sd_displacement_nibble is

    -- SpectrumDeck: keep displacement carry out of the upper-byte adder.
    function sd_add_disp(base : std_logic_vector(15 downto 0);
                         displacement : std_logic_vector(7 downto 0)) return std_logic_vector is
        variable low_sum : unsigned(8 downto 0);
        variable nibble_low, nibble_high0, nibble_high1 : unsigned(4 downto 0);
        variable high_base, high_plus, high_minus, high_result : std_logic_vector(7 downto 0);
    begin
        nibble_low := ('0' & unsigned(base(3 downto 0))) + ('0' & unsigned(displacement(3 downto 0)));
        nibble_high0 := ('0' & unsigned(base(7 downto 4))) + ('0' & unsigned(displacement(7 downto 4)));
        nibble_high1 := nibble_high0 + 1;
        if nibble_low(4) = '1' then
            low_sum := nibble_high1 & nibble_low(3 downto 0);
        else
            low_sum := nibble_high0 & nibble_low(3 downto 0);
        end if;
        high_base := base(15 downto 8);
        high_plus := std_logic_vector(unsigned(high_base) + 1);
        high_minus := std_logic_vector(unsigned(high_base) - 1);
        high_result := high_base;
        if displacement(7) = '0' and low_sum(8) = '1' then
            high_result := high_plus;
        elsif displacement(7) = '1' and low_sum(8) = '0' then
            high_result := high_minus;
        end if;
        return high_result & std_logic_vector(low_sum(7 downto 0));
    end function;

begin
 process
  type samples is array(natural range<>) of integer;
  constant highs:samples:=(0,1,127,128,254,255);
  variable base:std_logic_vector(15 downto 0);
  variable d:std_logic_vector(7 downto 0);
  variable got,expected:std_logic_vector(15 downto 0);
  variable count:integer:=0;
 begin
  for h in highs'range loop
   for lo in 0 to 255 loop
    for disp in 0 to 255 loop
     base:=std_logic_vector(to_unsigned(highs(h)*256+lo,16));
     d:=std_logic_vector(to_unsigned(disp,8));
     got:=sd_add_disp(base,d);expected:=std_logic_vector(signed(base)+signed(d));
     assert got=expected report "Displacement decomposition mismatch" severity failure;
     count:=count+1;
    end loop;
   end loop;
  end loop;
  for h in 0 to 255 loop
   for lo in 0 to 255 loop
    for disp in 0 to 255 loop
     if lo=0 or lo=127 or lo=128 or lo=255 then
      if disp=0 or disp=127 or disp=128 or disp=255 then
       base:=std_logic_vector(to_unsigned(h*256+lo,16));d:=std_logic_vector(to_unsigned(disp,8));
       assert sd_add_disp(base,d)=std_logic_vector(signed(base)+signed(d)) report "Upper byte boundary mismatch" severity failure;
       count:=count+1;
      end if;
     end if;
    end loop;
   end loop;
  end loop;
  report "PASS displacement decomposition pairs="&integer'image(count);stop;wait;
 end process;
end;
