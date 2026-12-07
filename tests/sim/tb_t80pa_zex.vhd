library IEEE;
use IEEE.std_logic_1164.all;
use IEEE.numeric_std.all;
use std.textio.all;

entity tb_t80pa_zex is
    generic (
        ROM_FILE          : string := "build/cpu_suites/zexdoc.com";
        MAX_TSTATES_M     : integer := 0; -- 0 = unlimited; otherwise stop after MAX_TSTATES_M million T-states
        PROGRESS_M        : integer := 50 -- print progress every PROGRESS_M million T-states (0 = off)
    );
end entity tb_t80pa_zex;

architecture sim of tb_t80pa_zex is
    signal RESET_n   : std_logic := '0';
    signal CLK       : std_logic := '0';
    signal CEN_p     : std_logic := '0';
    signal CEN_n     : std_logic := '0';
    signal WAIT_n    : std_logic := '1';
    signal INT_n     : std_logic := '1';
    signal NMI_n     : std_logic := '1';
    signal BUSRQ_n   : std_logic := '1';
    signal M1_n      : std_logic;
    signal MREQ_n    : std_logic;
    signal IORQ_n    : std_logic;
    signal RD_n      : std_logic;
    signal WR_n      : std_logic;
    signal RFSH_n    : std_logic;
    signal HALT_n    : std_logic;
    signal BUSAK_n   : std_logic;
    signal OUT0      : std_logic := '0';
    signal A         : std_logic_vector(15 downto 0);
    signal DI        : std_logic_vector(7 downto 0) := (others => '0');
    signal DO        : std_logic_vector(7 downto 0);
    signal R800_mode : std_logic := '0';
    signal REG       : std_logic_vector(211 downto 0);
    signal DIRSet    : std_logic := '0';
    signal DIR       : std_logic_vector(211 downto 0) := (others => '0');
begin
    dut : entity work.T80pa
        generic map (
            Mode => 0
        )
        port map (
            RESET_n   => RESET_n,
            CLK       => CLK,
            CEN_p     => CEN_p,
            CEN_n     => CEN_n,
            WAIT_n    => WAIT_n,
            INT_n     => INT_n,
            NMI_n     => NMI_n,
            BUSRQ_n   => BUSRQ_n,
            M1_n      => M1_n,
            MREQ_n    => MREQ_n,
            IORQ_n    => IORQ_n,
            RD_n      => RD_n,
            WR_n      => WR_n,
            RFSH_n    => RFSH_n,
            HALT_n    => HALT_n,
            BUSAK_n   => BUSAK_n,
            OUT0      => OUT0,
            A         => A,
            DI        => DI,
            DO        => DO,
            R800_mode => R800_mode,
            REG       => REG,
            DIRSet    => DIRSet,
            DIR       => DIR
        );

    process
        type ram_t is array (0 to 65535) of std_logic_vector(7 downto 0);
        variable ram : ram_t := (others => x"00");
        type byte_file is file of character;
        file bin_f : byte_file;
        variable ch_byte : character;
        variable load_addr : integer := 16#0100#;

        variable out_line : line;
        variable msg_line : line;
        variable bdos_c   : integer;
        variable bdos_e   : integer;
        variable bdos_de  : integer;
        variable str_idx  : integer;
        variable str_byte : integer;
        variable addr_i   : integer;

        variable init_dir : std_logic_vector(211 downto 0) := (others => '0');
        variable tstates_sub_m : integer := 0; -- 0 .. 999,999
        variable tstates_m     : integer := 0; -- millions of T-states
        variable next_prog_m   : integer := PROGRESS_M;
        variable m1_handled    : boolean := false;

        procedure emit_char(c_int : integer) is
            variable c : character;
        begin
            if c_int = 10 then -- LF
                if out_line /= null then
                    writeline(OUTPUT, out_line);
                else
                    write(out_line, string'(""));
                    writeline(OUTPUT, out_line);
                end if;
                flush(OUTPUT);
            elsif c_int >= 32 and c_int < 127 then
                c := character'val(c_int);
                write(out_line, c);
            end if;
        end procedure;

        procedure flush_out_line is
        begin
            if out_line /= null and out_line'length > 0 then
                writeline(OUTPUT, out_line);
            end if;
            flush(OUTPUT);
        end procedure;

        procedure clk_step(p_cen_p : std_logic; p_cen_n : std_logic) is
        begin
            CLK <= '0';
            CEN_p <= p_cen_p;
            CEN_n <= p_cen_n;
            if IORQ_n = '0' and RD_n = '0' then
                DI <= x"FF";
            else
                DI <= ram(to_integer(unsigned(A)));
            end if;
            if p_cen_n = '1' and MREQ_n = '0' and WR_n = '0' then
                addr_i := to_integer(unsigned(A));
                ram(addr_i) := DO;
            end if;
            wait for 5 ns;
            CLK <= '1';
            wait for 5 ns;
        end procedure;
    begin
        -- Load binary into RAM at 0x0100
        file_open(bin_f, ROM_FILE, READ_MODE);
        while not endfile(bin_f) and load_addr <= 65535 loop
            read(bin_f, ch_byte);
            ram(load_addr) := std_logic_vector(to_unsigned(character'pos(ch_byte), 8));
            load_addr := load_addr + 1;
        end loop;
        file_close(bin_f);

        -- CP/M zero page & BDOS entry stub at 0xF000
        ram(16#0000#) := x"76"; -- HALT on warm boot
        ram(16#0001#) := x"00";
        ram(16#0002#) := x"00";
        ram(16#0005#) := x"C3"; -- JP 0xF000
        ram(16#0006#) := x"00";
        ram(16#0007#) := x"F0";
        ram(16#F000#) := x"C9"; -- RET at BDOS trap

        -- DIR: PC = 0x0100 (bits 79..64), SP = 0xF000 (bits 63..48)
        init_dir(79 downto 64) := x"0100";
        init_dir(63 downto 48) := x"F000";

        RESET_n <= '0';
        DIRSet  <= '0';
        clk_step('0', '0');
        clk_step('0', '0');

        RESET_n <= '1';
        DIR     <= init_dir;
        DIRSet  <= '1';
        clk_step('0', '0');

        DIRSet <= '0';
        m1_handled := false;

        loop
            clk_step('1', '0');
            clk_step('0', '1');

            tstates_sub_m := tstates_sub_m + 1;
            if tstates_sub_m = 1000000 then
                tstates_sub_m := 0;
                tstates_m := tstates_m + 1;
                if PROGRESS_M > 0 and tstates_m >= next_prog_m then
                    if out_line /= null and out_line'length > 0 then
                        write(msg_line, string'("[PROGRESS] tstates_m="));
                        write(msg_line, tstates_m);
                        write(msg_line, string'(" current_line="));
                        write(msg_line, out_line.all);
                        writeline(OUTPUT, msg_line);
                    else
                        write(msg_line, string'("[PROGRESS] tstates_m="));
                        write(msg_line, tstates_m);
                        writeline(OUTPUT, msg_line);
                    end if;
                    flush(OUTPUT);
                    next_prog_m := next_prog_m + PROGRESS_M;
                end if;
                if MAX_TSTATES_M > 0 and tstates_m >= MAX_TSTATES_M then
                    flush_out_line;
                    write(msg_line, string'("[ZEX_TIMEOUT] tstates_m="));
                    write(msg_line, tstates_m);
                    writeline(OUTPUT, msg_line);
                    exit;
                end if;
            end if;

            if M1_n = '0' then
                if MREQ_n = '0' and RD_n = '0' and not m1_handled then
                    m1_handled := true;
                    if A = x"0000" or HALT_n = '0' then
                        flush_out_line;
                        write(msg_line, string'("[ZEX_DONE] tstates_m="));
                        write(msg_line, tstates_m);
                        write(msg_line, string'(" tstates_rem="));
                        write(msg_line, tstates_sub_m);
                        writeline(OUTPUT, msg_line);
                        exit;
                    elsif A = x"F000" then
                        bdos_c := to_integer(unsigned(REG(87 downto 80))); -- C
                        if bdos_c = 2 then
                            bdos_e := to_integer(unsigned(REG(103 downto 96))); -- E
                            emit_char(bdos_e);
                        elsif bdos_c = 9 then
                            bdos_de := to_integer(unsigned(REG(111 downto 96))); -- DE
                            for i in 0 to 4095 loop
                                str_idx := (bdos_de + i) mod 65536;
                                str_byte := to_integer(unsigned(ram(str_idx)));
                                exit when str_byte = 36; -- '$'
                                emit_char(str_byte);
                            end loop;
                        end if;
                    end if;
                end if;
            else
                m1_handled := false;
            end if;
        end loop;

        wait;
    end process;
end architecture sim;
