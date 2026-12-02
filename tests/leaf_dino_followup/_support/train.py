def comparison_fixture(images):
    from PIL import Image
    import hashlib
    rows=[]
    for source,split in [('plantseg','test'),('plantcity','external'),('imtiaz','external')]:
        for i,label in enumerate(('early_blight','late_blight','leaf_mold')):
            key=f'target-{source}-{label}';path=images/(key+'.png')
            Image.new('RGB',(21+len(rows),20),(100+i,120,130)).save(path)
            rows.append(dict(image_id=key,dataset_id=source,label_id=label,group_id=key,split=split,
                image_path=path.name,image_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),eligibility='leaf'))
    return dict(schema_version=1,synthetic=True,labels=['early_blight','late_blight','leaf_mold'],items=rows,
        source_cohort_sha256='a'*64,input_kind='whole_image',workflow='automatic_leaf_whole_image_v1')
