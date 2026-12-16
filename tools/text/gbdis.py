#!/usr/bin/env python3
"""Tiny Game Boy disassembler: python3 -I tools/text/gbdis.py BANK CPUADDR COUNT (bank 0 is fixed; others map at 0x4000)."""
import sys
R=['B','C','D','E','H','L','(HL)','A']
ALU=['ADD','ADC','SUB','SBC','AND','XOR','OR','CP']
CC=['NZ','Z','NC','C']
def dis_at(b,i,end):
    op=b[i]
    def b1(x): return b[i+x] if i+x<len(b) else 0
    def r8(x):
        v=b1(x); return (v-256 if v>=128 else v)
    def a16(x): return b1(x)|(b1(x+1)<<8)
    n=1; s=f'{op:02x}'
    if op==0x00: ins='NOP'
    elif op==0x10: ins='STOP'; n=2
    elif op in (0x01,0x11,0x21,0x31):
        reg=['BC','DE','HL','SP'][(op>>4)&3]; ins=f'LD {reg},${a16(1):04x}'; n=3
    elif op in (0x02,0x12,0x22,0x32): ins=f'LD ({["BC","DE","HL+","HL-"][op>>4]}),A'
    elif op in (0x0a,0x1a,0x2a,0x3a): ins=f'LD A,({["BC","DE","HL+","HL-"][op>>4]})'
    elif op in (0x09,0x19,0x29,0x39): ins=f'ADD HL,{["BC","DE","HL","SP"][op>>4]}'
    elif op in (0x03,0x13,0x23,0x33): ins=f'INC {["BC","DE","HL","SP"][op>>4]}'
    elif op in (0x0b,0x1b,0x2b,0x3b): ins=f'DEC {["BC","DE","HL","SP"][op>>4]}'
    elif op in range(4,0x40) and (op&7)==4: ins=f'INC {R[(op>>3)&7]}'
    elif op in range(4,0x40) and (op&7)==5: ins=f'DEC {R[(op>>3)&7]}'
    elif op in range(4,0x40) and (op&7)==6: ins=f'LD {R[(op>>3)&7]},${b1(1):02x}'; n=2
    elif op==0x07: ins='RLCA'
    elif op==0x0f: ins='RRCA'
    elif op==0x17: ins='RLA'
    elif op==0x1f: ins='RRA'
    elif op==0x27: ins='DAA'
    elif op==0x2f: ins='CPL'
    elif op==0x37: ins='SCF'
    elif op==0x3f: ins='CCF'
    elif op==0x08: ins=f'LD (${a16(1):04x}),SP'; n=3
    elif op==0x18: ins=f'JR ${i+2+r8(1):04x}'; n=2
    elif op in (0x20,0x28,0x30,0x38): ins=f'JR {CC[(op>>3)&3]},${i+2+r8(1):04x}'; n=2
    elif op in range(0x40,0x80): ins='HALT' if op==0x76 else f'LD {R[(op>>3)&7]},{R[op&7]}'
    elif op in range(0x80,0xc0): ins=f'{ALU[(op>>3)&7]} A,{R[op&7]}'
    elif op in (0xc0,0xc8,0xd0,0xd8): ins=f'RET {CC[(op>>3)&3]}'
    elif op in (0xc1,0xd1,0xe1,0xf1): ins=f'POP {["BC","DE","HL","AF"][(op>>4)&3]}'
    elif op in (0xc5,0xd5,0xe5,0xf5): ins=f'PUSH {["BC","DE","HL","AF"][(op>>4)&3]}'
    elif op in (0xc2,0xca,0xd2,0xda): ins=f'JP {CC[(op>>3)&3]},${a16(1):04x}'; n=3
    elif op==0xc3: ins=f'JP ${a16(1):04x}'; n=3
    elif op in (0xc4,0xcc,0xd4,0xdc): ins=f'CALL {CC[(op>>3)&3]},${a16(1):04x}'; n=3
    elif op==0xcd: ins=f'CALL ${a16(1):04x}'; n=3
    elif op in (0xc6,0xce,0xd6,0xde,0xe6,0xee,0xf6,0xfe): ins=f'{ALU[(op>>3)&7]} A,${b1(1):02x}'; n=2
    elif op in (0xc7,0xcf,0xd7,0xdf,0xe7,0xef,0xf7,0xff): ins=f'RST ${op&0x38:02x}'
    elif op in (0xc9,0xd9): ins='RET' if op==0xc9 else 'RETI'
    elif op==0xe0: ins=f'LDH (${b1(1):02x}),A'; n=2
    elif op==0xf0: ins=f'LDH A,(${b1(1):02x})'; n=2
    elif op in (0xe2,0xf2): ins='LD (C),A' if op==0xe2 else 'LD A,(C)'
    elif op==0xe8: ins=f'ADD SP,${r8(1)}'; n=2
    elif op==0xf8: ins=f'LD HL,SP+${r8(1)}'; n=2
    elif op==0xe9: ins='JP HL'
    elif op==0xf9: ins='LD SP,HL'
    elif op==0xea: ins=f'LD (${a16(1):04x}),A'; n=3
    elif op==0xfa: ins=f'LD A,(${a16(1):04x})'; n=3
    elif op==0xf3: ins='DI'
    elif op==0xfb: ins='EI'
    elif op==0xcb:
        cb=b1(1); n=2
        if cb<0x40: ins=f'{["RLC","RRC","RL","RR","SLA","SRA","SWAP","SRL"][cb>>3]} {R[cb&7]}'
        elif cb<0x80: ins=f'BIT {(cb>>3)&7},{R[cb&7]}'
        elif cb<0xc0: ins=f'RES {(cb>>3)&7},{R[cb&7]}'
        else: ins=f'SET {(cb>>3)&7},{R[cb&7]}'
    else: ins=f'DB ${op:02x}'
    bs=' '.join(f'{b[i+k]:02x}' for k in range(n))
    return i,n,bs+(' '*(9-len(bs)*3) if len(bs)<9 else ''),ins
import glob
rom=open(glob.glob(__file__.rsplit('/tools/',1)[0]+'/roms/*.gbc')[0],'rb').read()
def dis(bank,cpu,count):
    if bank==0:
        base=0; data=rom
        start=cpu
    else:
        start=bank*0x4000+(cpu-0x4000); data=rom
    i=start
    for _ in range(count):
        j,n,bs,ins=dis_at(data,i,None)
        if bank==0: addr=i
        else: addr=0x4000+(i-bank*0x4000)
        print(f'{addr:04x}: {bs} {ins}')
        i+=n
if __name__=='__main__':
    bank=int(sys.argv[1]); cpu=int(sys.argv[2],16); count=int(sys.argv[3])
    dis(bank,cpu,count)
