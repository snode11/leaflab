"""Local training and source-validation commands for Leaf Investigator."""
import argparse
import json


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True)
    fit=commands.add_parser('fit',help='Train a fresh two-stage source-only model on CPU')
    fit.add_argument('manifest');fit.add_argument('output');fit.add_argument('--encoder',required=True)
    fit.add_argument('--epochs',type=int,default=10);fit.add_argument('--policy-epochs',type=int,default=5)
    fit.add_argument('--minutes',type=float,required=True,help='Hard local wall-clock allowance')
    predict=commands.add_parser('predict',help='One fixed-budget source-validation policy stream')
    predict.add_argument('manifest');predict.add_argument('checkpoint');predict.add_argument('output')
    predict.add_argument('--policy',choices=('learned','random','fixed','preview_contrast'),default='learned')
    predict.add_argument('--adaptive',action='store_true',help='Separate exploratory utility-stopping regime')
    predict.add_argument('--synthetic',action='store_true')
    evaluate=commands.add_parser('evaluate',help='Metrics including errors and inconclusive predictions')
    evaluate.add_argument('manifest');evaluate.add_argument('predictions');evaluate.add_argument('output')
    evaluate.add_argument('--synthetic',action='store_true')
    args=parser.parse_args(argv)
    if args.command=='fit':
        import math,time
        if not math.isfinite(args.minutes) or args.minutes<=0:
            parser.error('--minutes must be finite and positive')
        from .investigator_train import fit_investigator
        result=fit_investigator(args.manifest,args.output,encoder_weights=args.encoder,
            epochs=args.epochs,policy_epochs=args.policy_epochs,deadline=time.time()+60*args.minutes)
    elif args.command=='predict':
        from .investigator_predict import predict_investigator
        result=predict_investigator(args.manifest,args.checkpoint,args.output,policy=args.policy,
                                   stop_on_nonpositive=args.adaptive,synthetic=args.synthetic)
    else:
        from .investigator_evaluate import evaluate_investigator
        result=evaluate_investigator(args.manifest,args.predictions,args.output,synthetic=args.synthetic)
    print(json.dumps(result,indent=2,allow_nan=False))
    if args.command=='fit' and not result['complete']:
        raise SystemExit(3)


if __name__=='__main__':
    main()
