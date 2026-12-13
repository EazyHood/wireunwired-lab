// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
`default_nettype none

module uart_rx #(
    parameter integer CLOCK_HZ = 50_000_000,
    parameter integer BAUD = 115_200
) (
    input  logic       clk,
    input  logic       rst_n,
    input  logic       rx,
    output logic [7:0] data_out,
    output logic       data_valid,
    output logic       framing_error
);
    localparam integer TICKS = (CLOCK_HZ + BAUD/2) / BAUD;
    localparam integer HALF = TICKS / 2;
    localparam integer WIDTH = $clog2(TICKS);
    typedef enum logic [2:0] {IDLE, START, DATA, STOP, WAIT_HIGH} state_t;
    state_t state;
    logic [WIDTH-1:0] timer;
    logic [2:0] bit_index;
    logic [7:0] shift;
    (* ASYNC_REG = "TRUE" *) logic meta, sample;

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            meta <= 1'b1;
            sample <= 1'b1;
        end else begin
            meta <= rx;
            sample <= meta;
        end
    end

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            data_out <= 0;
            shift <= 0;
            bit_index <= 0;
            timer <= 0;
            state <= IDLE;
            data_valid <= 0;
            framing_error <= 0;
        end else begin
            data_valid <= 0;
            framing_error <= 0;
            case (state)
                IDLE: if (!sample) begin
                    timer <= HALF - 1;
                    state <= START;
                end
                START: if (timer != 0) timer <= timer - 1'b1;
                       else if (sample) state <= IDLE;
                       else begin
                           bit_index <= 0;
                           timer <= TICKS - 1;
                           state <= DATA;
                       end
                DATA: if (timer != 0) timer <= timer - 1'b1;
                      else begin
                          shift[bit_index] <= sample;
                          timer <= TICKS - 1;
                          if (bit_index == 7) state <= STOP;
                          else bit_index <= bit_index + 1'b1;
                      end
                STOP: if (timer != 0) timer <= timer - 1'b1;
                      else if (sample) begin
                          data_out <= shift;
                          data_valid <= 1;
                          state <= IDLE;
                      end else begin
                          framing_error <= 1;
                          state <= WAIT_HIGH;
                      end
                WAIT_HIGH: if (sample) state <= IDLE;
                default: state <= IDLE;
            endcase
        end
    end
endmodule
`default_nettype wire
