from collections import Counter


def comp_enigma(in_data, block_size=8192):
    """Compression for the third stage bootloader (Philip Gage's BPE).

    Compresses data in blocks using Byte Pair Encoding and serializes the
    pair tables to match the exact format expected by decomp_enigma().

    Args:
        in_data: Input data as bytes or bytearray.
        block_size: Maximum uncompressed bytes per segment (default 8192).

    Returns:
        bytearray: Compressed data stream terminated by a 0x0000 segment size.
    """
    out_data = bytearray()

    for offset in range(0, len(in_data), block_size):
        block = bytearray(in_data[offset : offset + block_size])
        table1 = bytearray(range(256))
        table2 = bytearray(256)

        # Iteratively replace the most frequent adjacent byte pair with an unused byte
        while True:
            used = set(block)
            # Also exclude bytes already claimed as non-literal pair tokens
            used.update(i for i in range(256) if table1[i] != i)
            unused = [b for b in range(256) if b not in used]

            if not unused or len(block) < 2:
                break

            # Count adjacent pairs (avoiding overlapping identical pairs like 'aaa')
            pair_counts = Counter()
            i = 0
            while i < len(block) - 1:
                pair = (block[i], block[i + 1])
                pair_counts[pair] += 1
                if block[i] == block[i + 1] and i + 2 < len(block) and block[i + 2] == block[i]:
                    i += 2
                else:
                    i += 1

            if not pair_counts:
                break

            (left, right), count = pair_counts.most_common(1)[0]
            # Stop if replacing the pair won't save space (1 byte saved per occurrence
            # vs. ~2 bytes overhead in the header table)
            if count < 3:
                break

            token = unused[0]
            table1[token] = left
            table2[token] = right

            # Rewrite block with the new pair token
            new_block = bytearray()
            i = 0
            while i < len(block):
                if i < len(block) - 1 and block[i] == left and block[i + 1] == right:
                    new_block.append(token)
                    i += 2
                else:
                    new_block.append(block[i])
                    i += 1
            block = new_block

        # Serialize the pair table into the control-byte format expected by decomp_enigma
        packed_table = bytearray()
        idx = 0
        while idx < 256:
            if table1[idx] == idx:
                # Count consecutive literal entries (max skip is 128 -> control byte 255)
                skip = 0
                while idx + skip < 256 and table1[idx + skip] == (idx + skip) and skip < 128:
                    skip += 1

                packed_table.append(127 + skip)
                idx += skip

                # decomp_enigma immediately inspects the next index after a literal run
                # unless we've reached 256
                if idx < 256:
                    packed_table.append(table1[idx])
                    if table1[idx] != idx:
                        packed_table.append(table2[idx])
                    idx += 1
            else:
                # Count consecutive pair definitions (max run is 128 -> control byte 127)
                run = 0
                while idx + run < 256 and table1[idx + run] != (idx + run) and run < 128:
                    run += 1

                packed_table.append(run - 1)
                for j in range(run):
                    packed_table.append(table1[idx + j])
                    packed_table.append(table2[idx + j])
                idx += run

        # Write 2-byte big-endian payload length, packed dictionary, and compressed payload
        out_data.extend(len(block).to_bytes(2, "big"))
        out_data.extend(packed_table)
        out_data.extend(block)

    # Terminate stream with a 0-length segment
    out_data.extend((0).to_bytes(2, "big"))
    return out_data
