// SPDX-License-Identifier: MIT
// The line driver uses physical time. It does not share the DUT's divider.
`timescale 1ns/1ps
`default_nettype none
module tb;
    localparam realtime NOMINAL = 1.0e9 / 115200.0;
    reg clk = 0, rst_n = 0, rx = 1;
    wire [7:0] data_out;
    wire data_valid, framing_error;
    uart_rx dut(.*);
    always #10 clk = ~clk;

    integer good = 0, errors = 0, shifts = 0, noise = 0;
    integer i, band;
    reg pending = 0, want_error, last_pulse = 0;
    reg [7:0] expected, held = 0;
    realtime earliest, latest, width_ns;

    // Sample after NBA updates. Every output pulse needs an outstanding frame.
    always @(posedge clk) begin
        #1;
        if (!rst_n) begin
            if ({data_valid,framing_error,data_out} !== 10'b0)
                $fatal(1, "Reset did not clear outputs");
            last_pulse = 0;
            held = 0;
        end else begin
            if ((^{data_valid,framing_error,data_out}) === 1'bx)
                $fatal(1, "Unknown output at %t", $time);
            if (data_valid && framing_error)
                $fatal(1, "Conflicting strobes at %t", $time);
            if (!data_valid && data_out !== held)
                $fatal(1, "Output changed without valid strobe at %t", $time);
            if (data_valid || framing_error) begin
                if (last_pulse) $fatal(1, "Strobe lasted more than one cycle");
                if (!pending) $fatal(1, "Unexpected event at %t", $time);
                if ($realtime < earliest || $realtime > latest)
                    $fatal(1, "Event outside center of stop bit at %t", $time);
                if (framing_error !== want_error)
                    $fatal(1, "Expected framing_error=%b, got %b", want_error, framing_error);
                if (data_valid) begin
                    if (data_out !== expected)
                        $fatal(1, "Byte mismatch. Expected %02x, got %02x", expected, data_out);
                    held = data_out;
                    good = good + 1;
                end else errors = errors + 1;
                pending = 0;
            end
            last_pulse = data_valid || framing_error;
        end
    end

    task automatic frame(input [7:0] value, input reg bad, input realtime period);
        integer bit_no;
        begin
            if (pending) $fatal(1, "Previous frame not accounted for");
            expected = value;
            if ($test$plusargs("negative") && good == 0) expected = ~value;
            pending = 1;
            want_error = bad;
            // +/-2.5% baud drift moves the sample by up to a quarter bit.
            earliest = $realtime + 9.20 * period;
            latest   = $realtime + 9.80 * period;
            rx = 0;
            #(period);
            for (bit_no=0; bit_no<8; bit_no=bit_no+1) begin
                rx = value[bit_no];
                #(period);
            end
            rx = !bad;
            #(period);
            if (pending) $fatal(1, "Missing frame response for %02x", value);
        end
    endtask

    task automatic phase(input integer offset);
        begin
            @(posedge clk);
            #(offset);
            shifts = shifts + 1;
        end
    endtask

    initial begin
        #95000000;
        $fatal(1, "Watchdog expired");
    end

    initial begin
        #153;
        rst_n = 1;
        #(NOMINAL);
        // Explicit phase offsets in ns from the rising edge.
        phase(1);  frame(8'h00, 0, NOMINAL);
        phase(7);  frame(8'h55, 0, NOMINAL);
        phase(12); frame(8'haa, 0, NOMINAL);
        phase(19); frame(8'hff, 0, NOMINAL);
        $display("Directed 00 55 AA FF  | start offsets 1 7 12 19 ns");

        // No gap beyond the required stop bit.
        frame(8'h83, 0, NOMINAL);
        frame(8'h38, 0, NOMINAL);
        frame(8'h2e, 1, NOMINAL);
        #(13*NOMINAL); // A continuous low must not produce repeated errors.
        rx = 1;
        #(NOMINAL);
        frame(8'h5a, 0, NOMINAL);
        $display("Adjacent frames       | bad stop, persistent low and recovery");

        for (i=1; i<=4; i=i+1) begin
            phase(4*i);
            rx = 0;
            #(0.10*i*NOMINAL);
            rx = 1;
            #(11*NOMINAL);
            noise = noise + 1;
        end
        frame(8'h1c, 0, NOMINAL);
        // Abort in the fourth data bit. Force bus idle before release.
        rx = 0; #(NOMINAL);
        rx = 1; #(NOMINAL);
        rx = 0; #(2.36*NOMINAL);
        rst_n = 0; #4;
        if ({data_valid,framing_error,data_out} !== 10'b0)
            $fatal(1, "Asynchronous reset failed");
        rx = 1; #107;
        rst_n = 1; #(12*NOMINAL);
        frame(8'hc3, 0, NOMINAL);
        $display("Line faults           | four rejected glitches, mid-byte reset and restart");

        // Edges move relative to clk with each new bit. Entire bands are contiguous.
        for (band=-1; band<=1; band=band+1) begin
            width_ns = NOMINAL / (1.0 + band*0.025);
            for (i=0; i<256; i=i+1) begin
                frame(i[7:0], 0, width_ns);
                if ((i % 64) == 63) begin
                    frame(~i[7:0], 1, width_ns);
                    rx = 1;
                    #(width_ns);
                end
            end
            $display("Sweep %0.1f%% baud      | 256 values plus 4 stop faults", (1.0 + band*0.025)*100);
        end
        #(12*NOMINAL);
        if (pending || good != 777 || errors != 13 || shifts != 8 || noise != 4)
            $fatal(1, "Coverage mismatch. good=%0d faults=%0d", good, errors);
        $display("PASS  valid=%0d framing=%0d rejected_glitches=%0d", good, errors, noise);
        $finish;
    end
endmodule
`default_nettype wire
