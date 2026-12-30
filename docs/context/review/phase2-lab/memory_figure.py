from spell_figure import draw,read,E,BLUE,HOT,INK

if __name__=='__main__':
    draw(E.parent/'memory.pdf',read(E/'memory-events.json'),
         [('observed','Реанализ'),('all-same','Общая память'),('present-memory','По поверхности'),
          ('sufficient-memory','По предку')],
         [INK,'#7150a1',BLUE,HOT])
