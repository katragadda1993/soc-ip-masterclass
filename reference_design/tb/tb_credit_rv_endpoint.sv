// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module tb_credit_rv_endpoint;
    localparam int DATA_W = 32, DEPTH = 2, EPOCH_W = 4;
    localparam int TID_W = 1, COUNT_W = 2;
    logic clk = 0, rst_n = 0;
    logic [EPOCH_W-1:0] epoch_i = 0;
    logic req_valid = 0, req_ready;
    logic [DATA_W-1:0] req_data = '0;
    logic [TID_W-1:0] req_tid;
    logic [EPOCH_W-1:0] req_epoch;
    logic cpl_valid = 0;
    logic [TID_W-1:0] cpl_tid = '0;
    logic [EPOCH_W-1:0] cpl_epoch = '0;
    logic cpl_accept;
    logic [COUNT_W-1:0] outstanding_count, credits_available;
    logic stale_or_unknown_completion;

    always #5 clk = ~clk;
    credit_rv_endpoint #(
        .DATA_W(DATA_W), .DEPTH(DEPTH), .EPOCH_W(EPOCH_W),
        .TID_W(TID_W), .COUNT_W(COUNT_W)
    ) dut (.*);

    task automatic send_request(input logic [DATA_W-1:0] data);
        @(negedge clk);
        req_data = data;
        req_valid = 1;
        #1;
        if (!req_ready) $fatal(1, "request unexpectedly blocked");
        @(posedge clk);
        @(negedge clk);
        req_valid = 0;
    endtask

    task automatic send_completion(
        input logic [TID_W-1:0] tid,
        input logic [EPOCH_W-1:0] epoch,
        input logic expected_accept
    );
        @(negedge clk);
        cpl_tid = tid;
        cpl_epoch = epoch;
        cpl_valid = 1;
        #1;
        if (cpl_accept !== expected_accept)
            $fatal(1, "completion accept mismatch: got %0b expected %0b",
                   cpl_accept, expected_accept);
        @(posedge clk);
        @(negedge clk);
        cpl_valid = 0;
    endtask

    initial begin
        repeat (2) @(negedge clk);
        rst_n = 1;
        epoch_i = 4'h3;

        send_request(32'h1111_0001);
        if (outstanding_count != 1 || credits_available != 1)
            $fatal(1, "first allocation/count/credit mismatch");

        send_request(32'h2222_0002);
        if (outstanding_count != 2 || req_ready)
            $fatal(1, "endpoint did not apply full-depth backpressure");

        send_completion(1'b0, 4'h2, 1'b0);
        if (outstanding_count != 2)
            $fatal(1, "stale completion changed outstanding count");

        send_completion(1'b0, 4'h3, 1'b1);
        if (outstanding_count != 1 || credits_available != 1)
            $fatal(1, "valid completion did not return credit");

        @(negedge clk);
        rst_n = 0;
        repeat (2) @(negedge clk);
        rst_n = 1;
        epoch_i = 4'h4;
        if (outstanding_count != 0 || credits_available != 2)
            $fatal(1, "reset did not clear endpoint state");
        send_completion(1'b1, 4'h3, 1'b0);

        $display("PASS: allocation, backpressure, stale completion, credit return, reset");
        $finish;
    end
endmodule
