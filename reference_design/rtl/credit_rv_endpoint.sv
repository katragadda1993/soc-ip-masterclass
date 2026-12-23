// SPDX-License-Identifier: MIT
// Abstract transport endpoint for the multi-die SoC teaching reference.
// Original ready/valid + returned-credit contract; not a UCIe/CXL PHY.
module credit_rv_endpoint #(
    parameter int unsigned DATA_W = 128,
    parameter int unsigned DEPTH  = 4,
    parameter int unsigned EPOCH_W = 8,
    parameter int unsigned TID_W = (DEPTH <= 2) ? 1 : $clog2(DEPTH),
    parameter int unsigned COUNT_W = $clog2(DEPTH + 1)
) (
    input logic clk, input logic rst_n,
    input logic [EPOCH_W-1:0] epoch_i,
    input logic req_valid, output logic req_ready,
    input logic [DATA_W-1:0] req_data,
    output logic [TID_W-1:0] req_tid,
    output logic [EPOCH_W-1:0] req_epoch,
    input logic cpl_valid,
    input logic [TID_W-1:0] cpl_tid,
    input logic [EPOCH_W-1:0] cpl_epoch,
    output logic cpl_accept,
    output logic [COUNT_W-1:0] outstanding_count,
    output logic [COUNT_W-1:0] credits_available,
    output logic stale_or_unknown_completion
);
    logic [DEPTH-1:0] slot_busy;
    logic [EPOCH_W-1:0] slot_epoch [0:DEPTH-1];
    logic [TID_W-1:0] free_tid;
    logic free_found, issue_fire, completion_matches;

    always_comb begin
        free_found = 1'b0;
        free_tid = '0;
        for (int unsigned i = 0; i < DEPTH; i++) begin
            if (!slot_busy[i] && !free_found) begin
                free_found = 1'b1;
                free_tid = TID_W'(i);
            end
        end
    end

    assign req_ready = free_found && (outstanding_count < COUNT_W'(DEPTH));
    assign req_tid = free_tid;
    assign req_epoch = epoch_i;
    assign issue_fire = req_valid && req_ready;

    always_comb begin
        completion_matches = 1'b0;
        if (cpl_valid && (cpl_tid < TID_W'(DEPTH))) begin
            completion_matches = slot_busy[cpl_tid] &&
                                 (slot_epoch[cpl_tid] == cpl_epoch) &&
                                 (cpl_epoch == epoch_i);
        end
    end

    assign cpl_accept = completion_matches;
    assign stale_or_unknown_completion = cpl_valid && !completion_matches;
    assign credits_available = COUNT_W'(DEPTH) - outstanding_count;

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            slot_busy <= '0;
            outstanding_count <= '0;
            for (int unsigned i = 0; i < DEPTH; i++)
                slot_epoch[i] <= '0;
        end else begin
            if (issue_fire) begin
                slot_busy[free_tid] <= 1'b1;
                slot_epoch[free_tid] <= epoch_i;
            end
            if (cpl_accept)
                slot_busy[cpl_tid] <= 1'b0;

            case ({issue_fire, cpl_accept})
                2'b10: outstanding_count <= outstanding_count + 1'b1;
                2'b01: outstanding_count <= outstanding_count - 1'b1;
                default: outstanding_count <= outstanding_count;
            endcase
        end
    end

    // Payload buffering/flit serialization belongs in a separate integration block.
    logic unused_req_data;
    assign unused_req_data = ^req_data;

`ifndef SYNTHESIS
    property p_count_bounded;
        @(posedge clk) disable iff (!rst_n)
            outstanding_count <= COUNT_W'(DEPTH);
    endproperty
    assert property (p_count_bounded);

    property p_completion_is_owned;
        @(posedge clk) disable iff (!rst_n)
            cpl_accept |-> cpl_valid;
    endproperty
    assert property (p_completion_is_owned);

    property p_no_issue_without_slot;
        @(posedge clk) disable iff (!rst_n)
            issue_fire |-> req_ready;
    endproperty
    assert property (p_no_issue_without_slot);
`endif
endmodule
