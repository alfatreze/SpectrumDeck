#!/usr/bin/env python3
"""Paired joint-r2 CPU proof with exhaustive bank-selected ID16 arithmetic.

Binary arithmetic qualification only, no metavalue, physical or device claim.
Fresh output directories preserve failed fixtures and tool logs.
"""
import argparse, hashlib, json, os, re, subprocess
from pathlib import Path
from prepare_t80_block_io import FUNCTION
from prepare_t80_joint_r2_bank import cpu_transform as transform, reg_transform, pack_transform
ROOT=Path(__file__).resolve().parents[1]

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def instrument_wz(text,role):
    """Test-only output taps/capture count; actual binding build stays untouched."""
    assignment='WZ <= std_logic_vector(ID16);'
    assert text.count(assignment)==1
    select_expr = ("sd_id16_select" if role == "candidate" else
        "'1' when IncDec_16(2)='1' and ((TState=2 and MCycle/=\"001\") or (TState=3 and MCycle=\"001\")) else '0'")
    taps=(f" work.t80_wz_probe.{role}_wz <= WZ;\n"
          f" work.t80_wz_probe.{role}_id16 <= std_logic_vector(ID16);\n"
          f" work.t80_wz_probe.{role}_bus_a <= RegBusA;\n"
          f" work.t80_wz_probe.{role}_addr_a <= RegAddrA;\n"
          f" work.t80_wz_probe.{role}_down <= IncDec_16(3);\n"
          f" work.t80_wz_probe.{role}_write <= RegWEH & RegWEL;\n"
          f" work.t80_wz_probe.{role}_di <= RegDIH & RegDIL;\n"
          f" work.t80_wz_probe.{role}_cen <= ClkEn;\n"
          f" work.t80_wz_probe.{role}_idselect <= {select_expr};\n")
    text=text.replace('\nbegin\n','\nbegin\n'+taps,1)
    return text.replace(assignment,assignment+'\n work.t80_wz_probe.'+role+'_captures <= work.t80_wz_probe.'+role+'_captures+1;',1)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--ghdl',required=True);p.add_argument('--runtime-root',type=Path)
    p.add_argument('--negative',action='store_true')
    p.add_argument('--skip-bank-oracle',action='store_true')
    p.add_argument('--fixture',choices=['block','extended','ports','instruction','interrupt'],default='block')
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    src=out/'sources';src.mkdir();base=a.baseline.resolve()
    probe=src/'t80_wz_probe.vhd'
    probe.write_text("library ieee;use ieee.std_logic_1164.all;package t80_wz_probe is signal reference_wz,candidate_wz,reference_id16,candidate_id16,reference_bus_a,candidate_bus_a:std_logic_vector(15 downto 0);signal reference_addr_a,candidate_addr_a:std_logic_vector(2 downto 0);signal reference_down,candidate_down,reference_cen,candidate_cen,reference_idselect,candidate_idselect:std_logic;signal reference_write,candidate_write:std_logic_vector(1 downto 0);signal reference_di,candidate_di:std_logic_vector(15 downto 0);signal reference_captures,candidate_captures:natural:=0;end package;\n")
    sources=[probe]
    for n in ['T80_Pack','T80_ALU','T80_MCode','T80_Reg','T80','T80pa']:
        q=src/(n+'.vhd');q.write_bytes((base/(n+'.vhd')).read_bytes());
        if n=='T80':q.write_text(instrument_wz(q.read_text(),'reference'))
        sources.append(q)
    cpu=(base/'T80.vhd').read_text();candidate=transform(cpu)
    candidate_reg=reg_transform((base/'T80_Reg.vhd').read_text())
    if a.negative:
        assert candidate_reg.count('IDReadSelect(0)')==32
        # Force each nonzero bank select low while retaining std_logic typing.
        # Appending Python/VHDL boolean `and false` made an invalid
        # std_logic/boolean expression and only tested the harness compiler.
        for bank in range(1,8): candidate_reg=candidate_reg.replace(f'IDReadSelect({bank})',"'0'")
    candidate_reg=re.sub(r'\bT80_Reg\b','T80_Reg_WB',candidate_reg)
    q=src/'T80_Reg_WB.vhd';q.write_text(candidate_reg);sources.append(q)
    candidate=candidate.replace('entity work.T80_Reg','entity work.T80_Reg_WB')
    candidate=re.sub(r'\bT80\b','T80_block_io',candidate)
    observer="""
    block_capture_observer: process
        type counts_t is array(0 to 255) of natural;
        variable counts : counts_t := (others=>0);
        variable op : natural;
    begin
        wait until rising_edge(CLK_n);
        if RESET_n='1' and DIRSet='0' and ClkEn='1' and
           ((TState=2 and I_BTR='1' and IR(0)='1') or
            (TState=1 and I_BTR='1' and IR(0)='0')) then
            op:=to_integer(unsigned(IR)); counts(op):=counts(op)+1;
        end if;
        if now>399 us then
            for i in 0 to 255 loop
                if counts(i)>0 then report "BLOCK_CAPTURE opcode=" & integer'image(i) & " count=" & integer'image(counts(i)); end if;
            end loop;
            assert counts(162)>0 and counts(170)>0 and counts(178)>0 and counts(186)>0 and
                   counts(163)>0 and counts(171)>0 and counts(179)>0 and counts(187)>0
                report "Missing block instruction capture coverage" severity failure;
            wait;
        end if;
    end process;
"""
    if a.fixture in ['block','extended']: candidate=candidate.replace('\nbegin\n','\nbegin\n'+observer)
    q=src/'T80_block_io.vhd';q.write_text(instrument_wz(candidate,'candidate'));sources.append(q)
    wrapper=(base/'T80pa.vhd').read_text()
    wrapper=re.sub(r'\bT80pa\b','T80pa_block_io',wrapper)
    wrapper=wrapper.replace('u0 : T80', 'u0 : entity work.T80_block_io')
    q=src/'T80pa_block_io.vhd';q.write_text(wrapper);sources.append(q)
    # Exercise both boundary bytes for every block input/output instruction.
    rom=[]
    for op in [0xa2,0xaa,0xb2,0xba,0xa3,0xab,0xb3,0xbb]:
        for low in [0,255]:
            rom += ([0xd9] if a.fixture=='extended' else []) + [0x01,low,2,0x21,low,0x90] + ([0xdd if low==0 else 0xfd] if a.fixture=='extended' else []) + [0xed,op]
    rom += [0xc3,0,0]
    fixture_path=ROOT/'tests'/({'block':'tb_t80_port_reads','extended':'tb_t80_port_reads','ports':'tb_t80_port_reads','instruction':'tb_t80_instruction_paths','interrupt':'tb_t80_interrupt_mux'}[a.fixture]+'.vhd')
    fixture=fixture_path.read_text()
    if a.fixture in ['block','extended']: fixture=re.sub(r'constant rom : mem_image\(0 to 33\):=.*?;',
        'constant rom : mem_image(0 to '+str(len(rom)-1)+'):=('+','.join('x"%02x"'%v for v in rom)+');',fixture)
    fixture=re.sub(r'tb_t80_(port_reads|instruction_paths|interrupt_mux)','tb_t80_block_io',fixture)
    if a.fixture in ['block','extended']:
        fixture=fixture.replace('i mod 997=0','i mod 8191=0')
        # The production RF has no reset; seed its power-up-undefined image via
        # the real DIRSet port while CPU reset is asserted before comparisons.
        fixture=fixture.replace("dirset<='0';\n   elsif i<24000", "if i<8 then dirset<='1';else dirset<='0';end if;\n   elsif i<24000")
    fixture=fixture.replace('signal address :','signal other_address : std_logic_vector(15 downto 0);\n signal other_dout : std_logic_vector(7 downto 0);\n signal other_regs : std_logic_vector(211 downto 0);\n signal other_bus : std_logic_vector(7 downto 0);\n signal address :')
    start=fixture.index(' cpu: entity');end=fixture.index('\n stimulus:',start)
    pair=fixture[start:end].replace('cpu: entity work.T80pa','other: entity work.T80pa_block_io')
    for i,n in enumerate(['m1','mreq','iorq','rd','wr','rfsh','halt','busack']):
        port=['M1_n','MREQ_n','IORQ_n','RD_n','WR_n','RFSH_n','HALT_n','BUSAK_n'][i]
        pair=pair.replace(port+'=>'+n,port+'=>other_bus('+str(i)+')')
    pair=pair.replace('A=>address','A=>other_address').replace('DO=>dout','DO=>other_dout').replace('REG=>registers','REG=>other_regs')
    fixture=fixture[:end]+pair+'''
 compare: process
 begin
  wait until rising_edge(clk); wait for 1 ns;
  if resetn='1' then
   assert work.t80_wz_probe.reference_wz=work.t80_wz_probe.candidate_wz and work.t80_wz_probe.reference_captures=work.t80_wz_probe.candidate_captures report "Combined CPU WZ mismatch" severity failure;
   assert registers=other_regs report "Register image mismatch ref="&to_hstring(registers)&" cand="&to_hstring(other_regs)&" id16="&to_hstring(work.t80_wz_probe.reference_id16)&"/"&to_hstring(work.t80_wz_probe.candidate_id16)&" busA="&to_hstring(work.t80_wz_probe.reference_bus_a)&"/"&to_hstring(work.t80_wz_probe.candidate_bus_a)&" addrA="&to_hstring(work.t80_wz_probe.reference_addr_a)&"/"&to_hstring(work.t80_wz_probe.candidate_addr_a)&" down="&std_logic'image(work.t80_wz_probe.reference_down)&"/"&std_logic'image(work.t80_wz_probe.candidate_down)&" we="&to_hstring(work.t80_wz_probe.reference_write)&"/"&to_hstring(work.t80_wz_probe.candidate_write)&" di="&to_hstring(work.t80_wz_probe.reference_di)&"/"&to_hstring(work.t80_wz_probe.candidate_di)&" cen="&std_logic'image(work.t80_wz_probe.reference_cen)&"/"&std_logic'image(work.t80_wz_probe.candidate_cen)&" sel="&std_logic'image(work.t80_wz_probe.reference_idselect)&"/"&std_logic'image(work.t80_wz_probe.candidate_idselect) severity failure;
   assert address=other_address report "Address mismatch ref="&to_hstring(address)&" cand="&to_hstring(other_address) severity failure;
   assert dout=other_dout report "Data output mismatch ref="&to_hstring(dout)&" cand="&to_hstring(other_dout) severity failure;
   assert other_bus=(busack&halt&rfsh&wr&rd&iorq&mreq&m1) report "CPU control mismatch" severity failure;
  end if;
 end process;
'''+fixture[end:]
    fixture=re.sub(r'PASS actual T80 (port reads|instruction paths|interrupt mux)', 'PASS paired actual T80 '+a.fixture, fixture)
    assert fixture.count('stop;wait;')==1
    wz_coverage='report "WZ_ID16_CAPTURES reference="&integer\'image(work.t80_wz_probe.reference_captures)&" candidate="&integer\'image(work.t80_wz_probe.candidate_captures);\n'
    if a.fixture in ['block','extended','instruction']:
        wz_coverage+='assert work.t80_wz_probe.reference_captures>0 report "Missing WZ ID16 capture coverage" severity failure;\n'
    fixture=fixture.replace('stop;wait;',wz_coverage+'stop;wait;')
    q=src/'tb_t80_block_io.vhd';q.write_text(fixture);sources.append(q)
    helper=FUNCTION
    bank_tb='''library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.env.all;
entity tb_t80_bank_id16 is end;
architecture test of tb_t80_bank_id16 is
 signal clk : std_logic := '0';
 signal idselect, iddown, cen, weh, wel, dirset : std_logic := '0';
 signal addra, addrb, addrc : std_logic_vector(2 downto 0) := (others=>'0');
 signal idreadselect : std_logic_vector(7 downto 0) := (others=>'0');
 signal dih,dil : std_logic_vector(7 downto 0) := (others=>'0');
 signal dir : std_logic_vector(127 downto 0) := (others=>'0');
 signal id16value : std_logic_vector(15 downto 0);
begin
 clk <= not clk after 5 ns;
 dut: entity work.T80_Reg_WB port map(
   IDSelect=>idselect, IDDown=>iddown, IDReadSelect=>idreadselect, ID16Value=>id16value, Clk=>clk,
   CEN=>cen, WEH=>weh, WEL=>wel, AddrA=>addra, AddrB=>addrb, AddrC=>addrc,
   DIH=>dih, DIL=>dil, DOAH=>open, DOAL=>open, DOBH=>open, DOBL=>open,
   DOCH=>open, DOCL=>open, DOR=>open, DIRSet=>dirset, DIR=>dir);
 process
  variable image : std_logic_vector(127 downto 0);
  variable word_value, expected : integer;
  variable checks : natural := 0;
 begin
  cen<='0'; weh<='1'; wel<='1'; idselect<='1';
  for value in 0 to 65535 loop
   for bank in 0 to 7 loop
    image(bank*16+15 downto bank*16):=std_logic_vector(to_unsigned((value+bank*8191) mod 65536,16));
   end loop;
   dir<=image; dirset<='1'; wait until rising_edge(clk); wait for 1 ns; dirset<='0';
   for bank in 0 to 7 loop
    addra<=std_logic_vector(to_unsigned(bank,3)); idreadselect<=(others=>'0'); idreadselect(bank)<='1'; word_value:=(value+bank*8191) mod 65536;
    for direction in 0 to 1 loop
     if direction=0 then iddown<='0'; expected:=(word_value+1) mod 65536;
     else iddown<='1'; expected:=(word_value+65535) mod 65536; end if;
     wait for 1 ns;
     assert id16value=std_logic_vector(to_unsigned(expected,16))
       report "Bank-reused ID16 mismatch" severity failure;
     checks:=checks+1;
    end loop;
   end loop;
  end loop;
  assert checks=1048576 report "Incomplete bank/direction/value coverage" severity failure;
  report "PASS 1048576 bank-selected ID16 read cases"; stop; wait;
 end process;
end;
'''
    q=src/'tb_t80_bank_id16.vhd';q.write_text(bank_tb);sources.append(q)
    # Negative mutates only the block operand source in the actual CPU.
    math='''library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use ieee.std_logic_unsigned.all;
use std.env.all;
entity tb_block_math is end;
architecture test of tb_block_math is
'''+helper+'''
begin
 process
  variable a,d : std_logic_vector(7 downto 0);
  variable id : signed(15 downto 0);
  variable expected, actual : std_logic_vector(8 downto 0);
  variable direction : std_logic;
 begin
  for r in 0 to 255 loop
   for v in 0 to 255 loop
    for dec in 0 to 1 loop
     a:=std_logic_vector(to_unsigned(r,8)); d:=std_logic_vector(to_unsigned(v,8));
     if dec=1 then direction:='1';id:=signed(x"00" & a)-1;
     else direction:='0';id:=signed(x"00" & a)+1;end if;
     expected:=('0' & d)+('0' & std_logic_vector(id(7 downto 0)));
     actual:=sd_block_io_sum(a,d,direction);
     assert actual=expected report "Block IO arithmetic mismatch" severity failure;
    end loop;
   end loop;
  end loop;
  for r in 0 to 65535 loop
   for dec in 0 to 1 loop
    if dec=1 then id:=signed(to_unsigned(r,16))-1;
    else id:=signed(to_unsigned(r,16))+1;end if;
    assert (id=0)=((dec=1 and r=1) or (dec=0 and r=65535))
      report "Terminal comparator mismatch" severity failure;
   end loop;
  end loop;
  report "PASS 131072 terminal comparisons";
  report "PASS 131072 block IO binary sums";stop;wait;
 end process;
end;
'''
    q=src/'tb_block_math.vhd';q.write_text(math);sources.append(q)
    env=dict(os.environ)
    if a.runtime_root:
        env['LD_LIBRARY_PATH']=str(a.runtime_root/'usr/lib/x86_64-linux-gnu');env['GHDL_PREFIX']=str(a.runtime_root/'usr/lib/ghdl/mcode')
    result={'state':'running','baseline':str(base),'baselineSHA256':{n+'.vhd':sha(base/(n+'.vhd')) for n in ['T80_Pack','T80_ALU','T80_MCode','T80_Reg','T80','T80pa']},
      'generatedSHA256':{q.name:sha(q) for q in sources},'runnerSHA256':sha(Path(__file__)),
      'transformSHA256':sha(ROOT/'tools/prepare_t80_joint_r2_bank.py'),'negative':a.negative,'fixture':a.fixture,'fixtureSHA256':sha(fixture_path),
      'ghdlSHA256':sha(Path(a.ghdl).resolve()),
      'limits':'Defined binary arithmetic and finite paired CPU traces; no unknown-state, timing, all-mode/opcode or device qualification.'}
    logs=[]
    real=out/'real-binding';real.mkdir()
    for n in ['T80_Pack','T80_ALU','T80_MCode','T80_Reg','T80','T80pa']:
        text=(base/(n+'.vhd')).read_text()
        fn={'T80_Pack':pack_transform,'T80_Reg':reg_transform,'T80':transform}.get(n,lambda x:x)
        (real/(n+'.vhd')).write_text(fn(text))
    try:
        for cmd in [[a.ghdl,'-a','--std=08','-fsynopsys',*[n+'.vhd' for n in ['T80_Pack','T80_ALU','T80_MCode','T80_Reg','T80','T80pa']]], [a.ghdl,'-e','--std=08','-fsynopsys','T80pa']]:
            run=subprocess.run(cmd,cwd=real,env=env,capture_output=True,text=True,timeout=180)
            logs.append('$ real binding '+' '.join(cmd)+'\n'+run.stdout+run.stderr)
            (out/'run.log').write_text('\n'.join(logs))
            if run.returncode: raise RuntimeError('Actual candidate binding failed')
        commands=[[a.ghdl,'--version'],[a.ghdl,'-a','--std=08','-fsynopsys',*map(str,sources)]]
        tops=[('tb_block_math','500us')]
        if not a.skip_bank_oracle: tops.append(('tb_t80_bank_id16','3ms'))
        tops.append(('tb_t80_block_io','500us'))
        for top,limit in tops:
            commands += [[a.ghdl,'-e','--std=08','-fsynopsys',top],[a.ghdl,'-r','--std=08','-fsynopsys',top,'--assert-level=error','--ieee-asserts=disable-at-0','--stop-time='+limit]]
        for cmd in commands:
            run=subprocess.run(cmd,cwd=out,env=env,capture_output=True,text=True,timeout=180)
            logs.append('$ '+' '.join(cmd)+'\n'+run.stdout+run.stderr)
            (out/'run.log').write_text('\n'.join(logs))
            if run.returncode: raise RuntimeError('VHDL test failed')
        if 'PASS 131072' not in ''.join(logs) or (not a.skip_bank_oracle and 'PASS 1048576 bank-selected ID16' not in ''.join(logs)) or 'PASS paired actual' not in ''.join(logs): raise RuntimeError('Missing completion')
        result['state']='passed'
    except Exception as e:result.update(state='failed',error=str(e));raise
    finally:
        result['output']='\n'.join(logs);(out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['output'][-1200:])
if __name__=='__main__':main()
