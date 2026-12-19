"""Execute the real-data notebook in a fresh in-process Jupyter kernel, with outputs.

Uses execute_request and IOPub messages; does not claim external socket transport.
Run with the notebook extra installed, from any directory.
"""
import argparse
import json
import os
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    import nbformat
    from ipykernel.inprocess.manager import InProcessKernelManager
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write-outputs',action='store_true')
    args=parser.parse_args()
    path=ROOT/'notebooks/Real_World_Integration_and_Review.ipynb'
    os.chdir(path.parent)
    nb=nbformat.read(path,as_version=4)
    manager=InProcessKernelManager();manager.start_kernel()
    client=manager.client();client.start_channels();count=0
    try:
        for index,cell in enumerate(nb.cells):
            if cell.cell_type!='code':continue
            message_id=client.execute(cell.source,store_history=True)
            collected=[]
            while True:
                message=client.get_iopub_msg(timeout=240)
                if message.get('parent_header',{}).get('msg_id') not in (None,message_id):continue
                kind,content=message['msg_type'],message['content']
                if kind=='error':raise RuntimeError(f'Cell {index+1}: {content}')
                if kind=='status' and content['execution_state']=='idle':break
                if kind in {'stream','display_data','execute_result'}:collected.append(nbformat.v4.output_from_msg(message))
            count+=1;cell.execution_count=count;cell.outputs=collected
        nbformat.validate(nb)
        if args.write_outputs:nbformat.write(nb,path)
        summary=manager.kernel.shell.user_ns['summary']
        record={'status':'passed','code_cells':count,'execution':'fresh in-process Jupyter kernel, execute_request/IOPub',
                'external_socket_transport':'Unavailable in managed environment; not claimed',
                'case_study':summary}
        (ROOT/'benchmarks/real_notebook_validation.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
        print(f'Real-data notebook: {count} code cells passed; notebook schema valid.')
    finally:
        client.stop_channels();manager.shutdown_kernel()


if __name__=='__main__':main()
