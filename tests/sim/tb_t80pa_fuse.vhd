library IEEE;
use IEEE.std_logic_1164.all;
use IEEE.numeric_std.all;
use std.textio.all;

entity tb_t80pa_fuse is
    generic (
        VECTOR_FILE : string := "build/cpu_suites/fuse_vectors.txt";
        OUTPUT_FILE : string := "build/cpu_suites/fuse_results.txt"
    );
end entity tb_t80pa_fuse;

architecture sim of tb_t80pa_fuse is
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
        variable ram      : ram_t := (others => x"00");
        variable init_ram : ram_t := (others => x"00");

        type addr_list_t is array (0 to 4095) of integer;
        variable touched_addrs : addr_list_t := (others => 0);
        variable touched_count : integer := 0;

        procedure mark_touched(addr : integer) is
        begin
            if touched_count < 4096 then
                touched_addrs(touched_count) := addr;
                touched_count := touched_count + 1;
            end if;
        end procedure;

        file vec_f : text;
        file out_f : text;
        variable l_in  : line;
        variable l_out : line;
        variable ok    : boolean;

        variable test_name_buf : string(1 to 64);
        variable test_name_len : integer;
        variable dir_vec       : std_logic_vector(211 downto 0);
        variable tstates_limit : integer;
        variable addr_i        : integer;
        variable val_i         : integer;
        variable val_vec       : std_logic_vector(7 downto 0);

        variable tstates       : integer;
        variable prev_m1_n     : std_logic;
        variable m1_captured   : boolean;
        variable prefix_mode   : integer; -- 0=NONE, 1=XY(DD/FD), 2=ED, 3=CB
        variable op_byte       : std_logic_vector(7 downto 0);
        variable done_test     : boolean;
        variable halted_char   : character;

        procedure clk_step(p_cen_p : std_logic; p_cen_n : std_logic) is
        begin
            CEN_p <= p_cen_p;
            CEN_n <= p_cen_n;
            CLK <= '0';
            wait for 1 ns;
            if IORQ_n = '0' and RD_n = '0' then
                DI <= A(15 downto 8);
            else
                DI <= ram(to_integer(unsigned(A)));
            end if;
            if p_cen_n = '1' and MREQ_n = '0' and WR_n = '0' then
                addr_i := to_integer(unsigned(A));
                if ram(addr_i) /= DO then
                    mark_touched(addr_i);
                end if;
                ram(addr_i) := DO;
            end if;
            wait for 4 ns;
            CLK <= '1';
            wait for 5 ns;
        end procedure;

        procedure update_prefix(b : std_logic_vector(7 downto 0); mode : inout integer) is
        begin
            if mode = 0 then
                if b = x"DD" or b = x"FD" then
                    mode := 1;
                elsif b = x"ED" then
                    mode := 2;
                elsif b = x"CB" then
                    mode := 3;
                else
                    mode := 0;
                end if;
            elsif mode = 1 then
                if b = x"DD" or b = x"FD" then
                    mode := 1;
                elsif b = x"ED" then
                    mode := 2;
                elsif b = x"CB" then
                    mode := 0; -- DD CB d op: d and op are non-M1 reads
                else
                    mode := 0;
                end if;
            else
                mode := 0;
            end if;
        end procedure;
    begin
        file_open(vec_f, VECTOR_FILE, READ_MODE);
        file_open(out_f, OUTPUT_FILE, WRITE_MODE);

        while not endfile(vec_f) loop
            readline(vec_f, l_in);
            exit when l_in'length = 0;

            -- Read test name
            test_name_buf := (others => ' ');
            test_name_len := l_in'length;
            if test_name_len > 64 then
                test_name_len := 64;
            end if;
            for i in 1 to test_name_len loop
                read(l_in, test_name_buf(i));
            end loop;

            -- Clear previous test RAM
            for i in 0 to touched_count - 1 loop
                ram(touched_addrs(i)) := x"00";
                init_ram(touched_addrs(i)) := x"00";
            end loop;
            touched_count := 0;

            -- Read DIR (53 hex chars) and tstates_limit
            readline(vec_f, l_in);
            hread(l_in, dir_vec, ok);
            assert ok report "Failed to read DIR hex for " & test_name_buf(1 to test_name_len) severity failure;
            read(l_in, tstates_limit);

            -- Read initial RAM bytes until addr = -1
            loop
                readline(vec_f, l_in);
                read(l_in, addr_i);
                exit when addr_i < 0;
                read(l_in, val_i);
                val_vec := std_logic_vector(to_unsigned(val_i, 8));
                ram(addr_i) := val_vec;
                init_ram(addr_i) := val_vec;
                mark_touched(addr_i);
            end loop;

            -- Reset and load DIR
            RESET_n <= '0';
            DIRSet  <= '0';
            DIR     <= (others => '0');
            clk_step('0', '0');
            clk_step('0', '0');

            RESET_n <= '1';
            DIR     <= dir_vec;
            DIRSet  <= '1';
            clk_step('0', '0');

            DIRSet  <= '0';
            tstates := 0;
            prefix_mode := 0;
            m1_captured := false;
            done_test := false;

            -- Start T1 of first instruction
            clk_step('1', '0');
            prev_m1_n := M1_n; -- '0'
            clk_step('0', '1');
            tstates := 1;

            while not done_test loop
                -- Check opcode capture right before CEN_p advances T2 -> T3
                if M1_n = '0' and MREQ_n = '0' and RD_n = '0' and not m1_captured then
                    op_byte := ram(to_integer(unsigned(A)));
                    m1_captured := true;
                end if;

                prev_m1_n := M1_n;
                clk_step('1', '0');

                -- Check if M1_n just rose (T2 -> T3): commit prefix state
                if prev_m1_n = '0' and M1_n = '1' then
                    if m1_captured then
                        update_prefix(op_byte, prefix_mode);
                        m1_captured := false;
                    end if;
                end if;

                -- Check if M1_n just fell ('1' -> '0'): instruction/M1 boundary
                if prev_m1_n = '1' and M1_n = '0' then
                    m1_captured := false;
                    if prefix_mode = 0 and tstates >= tstates_limit then
                        -- Finish this CEN_n half and run 1 T1->T2 CEN_p edge to flush T80 writeback
                        clk_step('0', '1');
                        clk_step('1', '0');
                        done_test := true;
                        exit;
                    end if;
                end if;

                clk_step('0', '1');
                tstates := tstates + 1;

                if tstates > 100000 then
                    report "Timeout on test " & test_name_buf(1 to test_name_len) severity warning;
                    done_test := true;
                    exit;
                end if;
            end loop;

            -- Write result:
            -- Line 1: <test_name>
            -- Line 2: <53_hex_REG> <tstates> <halted>
            -- Line 3+: <addr_dec> <val_dec> ... terminated by -1
            write(l_out, test_name_buf(1 to test_name_len));
            writeline(out_f, l_out);

            hwrite(l_out, REG);
            write(l_out, string'(" "));
            write(l_out, tstates);
            if HALT_n = '0' then
                halted_char := '1';
            else
                halted_char := '0';
            end if;
            write(l_out, string'(" "));
            write(l_out, halted_char);
            writeline(out_f, l_out);

            for i in 0 to touched_count - 1 loop
                addr_i := touched_addrs(i);
                if ram(addr_i) /= init_ram(addr_i) then
                    -- Avoid duplicate prints if touched multiple times by resetting init_ram after print
                    write(l_out, addr_i);
                    write(l_out, string'(" "));
                    write(l_out, to_integer(unsigned(ram(addr_i))));
                    writeline(out_f, l_out);
                    init_ram(addr_i) := ram(addr_i);
                end if;
            end loop;
            write(l_out, -1);
            writeline(out_f, l_out);
        end loop;

        file_close(vec_f);
        file_close(out_f);
        report "FUSE simulation complete." severity note;
        wait;
    end process;
end architecture sim;
