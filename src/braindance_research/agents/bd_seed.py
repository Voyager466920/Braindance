"""Initial, editable researcher. This source is executed only by bd_isolate."""

SOURCE = r"""
def compute(role, query, papers, inputs, skill):
    if role == 'survey':
        return [len(set(query.split()) & set(p['title'].split())) for p in papers]
    # INSERT SPECIALIST
    return [sum(row) for row in zip(*inputs.values())]

def features(text, mode):
    words=text.split()
    if mode == 'tokens':
        return set(words)
    if mode == 'stems':
        return set(w[:4] for w in words if len(w)>2)
    if mode == 'pairs':
        return set(zip(words,words[1:]))
    return set(text[i:i+3] for i in range(len(text)-2))

def signal(query,papers,field,mode,power,penalty):
    q=features(query,mode)
    docs=[features(p[field],mode) for p in papers]
    weight={w: (1+sum(w in d for d in docs))**(-power) for w in q}
    return [sum(weight[w] for w in sorted(q & d))/(1+len(d))**penalty for d in docs]

def mutate(agent,feedback,nonce):
    # Fit a program fragment to the parent's actual retrieval errors.
    graph,skills=agent['graph'],agent['skills']
    senior=graph[-1]
    specialists=graph[1:-1]
    if specialists and (nonce % 4 == 3 or len(specialists)>=5):
        old=specialists[nonce % len(specialists)]['role']
        skills.pop(old)
        graph=[n for n in graph if n['role']!=old]
        for n in graph:
            n['inputs']=[i for i in n['inputs'] if i!=old]
        start='    # begin '+old
        end='    # end '+old+'\n'
        agent['source']=agent['source'].split(start)[0]+agent['source'].split(end)[1]
    choices=[]
    for field in ['abstract','title']:
        for mode in ['stems','tokens','pairs','trigrams']:
            for power in [0,1]:
                for penalty in [0,0.5]:
                    name=field+mode+str(power)+str(int(penalty*2))
                    if name in skills: continue
                    gain=0
                    for case in feedback:
                        result=signal(case['query'],[case['gold'],case['wrong']],field,mode,power,penalty)
                        gain+=(result[0]>result[1])-(result[0]<result[1])
                    choices.append((gain,name,field,mode,power,penalty))
    best=sorted(choices,reverse=True)[nonce%min(6,len(choices))]
    gain,name,field,mode,power,penalty=best
    # Generate an executable branch with the chosen scoring expression and data flow.
    code="    # begin "+name+"\n    if role == '"+name+"':\n"
    code+="        raw=signal(query,papers,'"+field+"','"+mode+"',"+str(power)+","+str(penalty)+")\n"
    code+="        scale=max(raw)+0.000001\n"
    upstream=[]
    if nonce%2:
        upstream=['survey']
        code+="        raw=[a*(1+0.15*b) for a,b in zip(raw,inputs['survey'])]\n"
    code+="        return [skill['weight']*r/scale for r in raw]\n    # end "+name+"\n"
    agent['source']=agent['source'].replace('    # INSERT SPECIALIST',code+'    # INSERT SPECIALIST',1)
    skills[name]={'instruction':'Compare '+mode+' in the '+field+' and flag a matching mechanism. Explain what the match misses.','weight':2+nonce%5}
    graph.insert(len(graph)-1,{'role':name,'inputs':upstream})
    senior['inputs'].append(name)
    agent['graph']=graph
    return agent
"""


def seed():
    return dict(
        source=SOURCE,
        skills={
            "survey": {"instruction": "Find title-level neighbors."},
            "editor": {
                "instruction": "Combine candidate rankings and identify conflicting evidence."
            },
        },
        graph=[dict(role="survey", inputs=[]), dict(role="editor", inputs=["survey"])],
    )
